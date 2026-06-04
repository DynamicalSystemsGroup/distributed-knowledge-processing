"""CRUD operations for discourse graphs via Flexo MMS API.

This module provides functions for:
- Creating orgs, repos, and branches
- Adding discourse nodes and edges via SPARQL UPDATE
- Querying nodes via SPARQL SELECT
- Fetching graph data
"""

import uuid
from datetime import datetime, timezone
from typing import Optional

import requests

from flexo_poc.config import (
    InstanceConfig,
    ORG_NAME,
    REPO_NAME,
    MAIN_BRANCH,
    POLICIES_BRANCH,
    ONTOLOGY_BRANCH,
    ingested_branch_name,
    HTTP_TIMEOUT,
)
from flexo_poc.auth import auth_headers


class FlexoError(Exception):
    """Raised when a Flexo API call fails."""
    pass


# RDF namespace prefixes for SPARQL queries
SPARQL_PREFIXES = """
PREFIX rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>
PREFIX owl:  <http://www.w3.org/2002/07/owl#>
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX dg:   <http://example.org/dg/1.0/>
PREFIX eng:  <http://example.org/eng/1.0/>
PREFIX dct:  <http://purl.org/dc/terms/>
PREFIX mms:  <https://mms.openmbee.org/rdf/ontology/>
"""


def _api_url(config: InstanceConfig, path: str) -> str:
    """Build full API URL for a path."""
    return f"{config.layer1_url}{path}"


def _branch_url(config: InstanceConfig, branch: str) -> str:
    """Build URL for a branch endpoint."""
    return _api_url(config, f"/orgs/{ORG_NAME}/repos/{REPO_NAME}/branches/{branch}")


# -----------------------------------------------------------------------------
# Setup operations (create org, repo, branches)
# -----------------------------------------------------------------------------


def create_org(config: InstanceConfig, token: str) -> None:
    """Create the discourse org if it doesn't exist."""
    url = _api_url(config, f"/orgs/{ORG_NAME}")
    headers = {**auth_headers(token), "Content-Type": "text/turtle"}
    body = f'<> dct:title "{ORG_NAME}"@en .'

    response = requests.put(url, headers=headers, data=body, timeout=HTTP_TIMEOUT)
    # 200 = created, 409 = already exists (both OK)
    if response.status_code not in (200, 201, 409):
        raise FlexoError(f"Failed to create org: {response.status_code} {response.text}")


def create_repo(config: InstanceConfig, token: str) -> None:
    """Create the knowledge repo if it doesn't exist."""
    url = _api_url(config, f"/orgs/{ORG_NAME}/repos/{REPO_NAME}")
    headers = {**auth_headers(token), "Content-Type": "text/turtle"}
    body = f'<> dct:title "{REPO_NAME}"@en .'

    response = requests.put(url, headers=headers, data=body, timeout=HTTP_TIMEOUT)
    if response.status_code not in (200, 201, 409):
        raise FlexoError(f"Failed to create repo: {response.status_code} {response.text}")


def create_branch(config: InstanceConfig, token: str, branch_name: str,
                  from_branch: str = MAIN_BRANCH) -> None:
    """Create a branch if it doesn't exist."""
    url = _branch_url(config, branch_name)
    headers = {**auth_headers(token), "Content-Type": "text/turtle"}
    body = f'<> dct:title "{branch_name}"@en .\n<> mms:ref <./{from_branch}> .'

    response = requests.put(url, headers=headers, data=body, timeout=HTTP_TIMEOUT)
    if response.status_code not in (200, 201, 409):
        raise FlexoError(f"Failed to create branch {branch_name}: {response.status_code} {response.text}")


def setup_instance(config: InstanceConfig, token: str) -> None:
    """Set up the full org/repo/branch structure for an instance."""
    create_org(config, token)
    create_repo(config, token)
    # Main branch is created automatically with the repo
    create_branch(config, token, POLICIES_BRANCH)
    create_branch(config, token, ONTOLOGY_BRANCH)


def load_ontology(config: InstanceConfig, token: str, ontology_turtle: str) -> None:
    """Load ontology into the ontology branch."""
    url = f"{_branch_url(config, ONTOLOGY_BRANCH)}/graph"
    headers = {**auth_headers(token), "Content-Type": "text/turtle"}

    response = requests.put(url, headers=headers, data=ontology_turtle, timeout=HTTP_TIMEOUT)
    if response.status_code not in (200, 201):
        raise FlexoError(f"Failed to load ontology: {response.status_code} {response.text}")


# -----------------------------------------------------------------------------
# Node operations
# -----------------------------------------------------------------------------


def generate_node_id() -> str:
    """Generate a unique 8-character node ID."""
    return uuid.uuid4().hex[:8]


def add_node(
    config: InstanceConfig,
    token: str,
    node_type: str,
    label: str,
    content: str,
    node_id: Optional[str] = None,
    extra_triples: Optional[str] = None,
    branch: str = MAIN_BRANCH,
) -> str:
    """Add a discourse node via SPARQL UPDATE.

    Parameters
    ----------
    config : InstanceConfig
        Instance configuration.
    token : str
        JWT auth token.
    node_type : str
        Type of node (e.g., 'Question', 'Claim', 'Evidence', 'Decision').
    label : str
        Short label for the node.
    content : str
        Full content/description of the node.
    node_id : str, optional
        Custom node ID. If not provided, one is generated.
    extra_triples : str, optional
        Additional Turtle triples to add (without subject).
    branch : str
        Branch to add to (default: main).

    Returns
    -------
    str
        URI of the created node.
    """
    if node_id is None:
        node_id = generate_node_id()

    node_uri = config.node_uri(node_type, node_id)
    timestamp = datetime.now(timezone.utc).isoformat()

    # Map node type to RDF type
    type_map = {
        "question": "dg:Question",
        "claim": "dg:Claim",
        "evidence": "dg:Evidence",
        "source": "dg:Source",
        "decision": "eng:Decision",
        "assumption": "eng:Assumption",
    }
    rdf_type = type_map.get(node_type.lower(), f"dg:{node_type}")

    # Escape content for Turtle string literal
    escaped_content = content.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    escaped_label = label.replace("\\", "\\\\").replace('"', '\\"')

    extra = extra_triples if extra_triples else ""

    # Note: Flexo branch is the graph context; no GRAPH clause needed
    sparql = f"""{SPARQL_PREFIXES}

INSERT DATA {{
    <{node_uri}> a {rdf_type} ;
        rdfs:label "{escaped_label}" ;
        dg:content "{escaped_content}" ;
        dg:created "{timestamp}"^^xsd:dateTime .
    {extra}
}}
"""

    url = f"{_branch_url(config, branch)}/update"
    headers = {**auth_headers(token), "Content-Type": "application/sparql-update"}

    response = requests.post(url, headers=headers, data=sparql, timeout=HTTP_TIMEOUT)
    if response.status_code not in (200, 201, 204):
        raise FlexoError(f"Failed to add node: {response.status_code} {response.text}")

    return node_uri


def add_edge(
    config: InstanceConfig,
    token: str,
    subject_uri: str,
    predicate: str,
    object_uri: str,
    branch: str = MAIN_BRANCH,
) -> None:
    """Add an edge (triple) to the discourse graph.

    Parameters
    ----------
    config : InstanceConfig
        Instance configuration.
    token : str
        JWT auth token.
    subject_uri : str
        URI of the subject node.
    predicate : str
        Predicate (e.g., 'dg:supports', 'eng:decision').
    object_uri : str
        URI of the object node.
    branch : str
        Branch to add to (default: main).
    """
    # Note: Flexo branch is the graph context; no GRAPH clause needed
    sparql = f"""{SPARQL_PREFIXES}

INSERT DATA {{
    <{subject_uri}> {predicate} <{object_uri}> .
}}
"""

    url = f"{_branch_url(config, branch)}/update"
    headers = {**auth_headers(token), "Content-Type": "application/sparql-update"}

    response = requests.post(url, headers=headers, data=sparql, timeout=HTTP_TIMEOUT)
    if response.status_code not in (200, 201, 204):
        raise FlexoError(f"Failed to add edge: {response.status_code} {response.text}")


def add_literal(
    config: InstanceConfig,
    token: str,
    subject_uri: str,
    predicate: str,
    value: str,
    datatype: str = "xsd:string",
    branch: str = MAIN_BRANCH,
) -> None:
    """Add a literal property to a node.

    Parameters
    ----------
    config : InstanceConfig
        Instance configuration.
    token : str
        JWT auth token.
    subject_uri : str
        URI of the subject node.
    predicate : str
        Predicate (e.g., 'eng:decisionStatus').
    value : str
        Literal value.
    datatype : str
        XSD datatype (default: xsd:string).
    branch : str
        Branch to add to (default: main).
    """
    escaped_value = value.replace("\\", "\\\\").replace('"', '\\"')

    # Note: Flexo branch is the graph context; no GRAPH clause needed
    sparql = f"""{SPARQL_PREFIXES}

INSERT DATA {{
    <{subject_uri}> {predicate} "{escaped_value}"^^{datatype} .
}}
"""

    url = f"{_branch_url(config, branch)}/update"
    headers = {**auth_headers(token), "Content-Type": "application/sparql-update"}

    response = requests.post(url, headers=headers, data=sparql, timeout=HTTP_TIMEOUT)
    if response.status_code not in (200, 201, 204):
        raise FlexoError(f"Failed to add literal: {response.status_code} {response.text}")


# -----------------------------------------------------------------------------
# Query operations
# -----------------------------------------------------------------------------


def query_nodes(
    config: InstanceConfig,
    token: str,
    node_type: Optional[str] = None,
    branch: str = MAIN_BRANCH,
) -> list[dict]:
    """Query discourse nodes from the graph.

    Parameters
    ----------
    config : InstanceConfig
        Instance configuration.
    token : str
        JWT auth token.
    node_type : str, optional
        Filter by node type (e.g., 'dg:Question').
    branch : str
        Branch to query (default: main).

    Returns
    -------
    list[dict]
        List of node bindings with 'node', 'type', 'label', 'content' keys.
    """
    type_filter = f"?node a {node_type} ." if node_type else ""

    # Note: Flexo branch is the graph context; no FROM clause needed
    sparql = f"""{SPARQL_PREFIXES}

SELECT ?node ?type ?label ?content
WHERE {{
    ?node a ?type .
    ?type rdfs:subClassOf* dg:DiscourseNode .
    {type_filter}
    OPTIONAL {{ ?node rdfs:label ?label }}
    OPTIONAL {{ ?node dg:content ?content }}
}}
"""

    url = f"{_branch_url(config, branch)}/query"
    headers = {
        **auth_headers(token),
        "Content-Type": "application/sparql-query",
        "Accept": "application/sparql-results+json",
    }

    response = requests.post(url, headers=headers, data=sparql, timeout=HTTP_TIMEOUT)
    if response.status_code != 200:
        raise FlexoError(f"Query failed: {response.status_code} {response.text}")

    return response.json().get("results", {}).get("bindings", [])


def get_graph(
    config: InstanceConfig,
    token: str,
    branch: str = MAIN_BRANCH,
    accept: str = "text/turtle",
) -> str:
    """Fetch the entire graph from a branch.

    Parameters
    ----------
    config : InstanceConfig
        Instance configuration.
    token : str
        JWT auth token.
    branch : str
        Branch to fetch (default: main).
    accept : str
        Accept header for response format (default: text/turtle).

    Returns
    -------
    str
        Graph content in requested format.
    """
    url = f"{_branch_url(config, branch)}/graph"
    headers = {**auth_headers(token), "Accept": accept}

    response = requests.get(url, headers=headers, timeout=HTTP_TIMEOUT)
    if response.status_code != 200:
        raise FlexoError(f"Failed to get graph: {response.status_code} {response.text}")

    return response.text


def put_graph(
    config: InstanceConfig,
    token: str,
    turtle_data: str,
    branch: str = MAIN_BRANCH,
) -> None:
    """Replace the entire graph on a branch.

    Parameters
    ----------
    config : InstanceConfig
        Instance configuration.
    token : str
        JWT auth token.
    turtle_data : str
        Turtle-formatted RDF data.
    branch : str
        Branch to update (default: main).
    """
    url = f"{_branch_url(config, branch)}/graph"
    headers = {**auth_headers(token), "Content-Type": "text/turtle"}

    response = requests.put(url, headers=headers, data=turtle_data, timeout=HTTP_TIMEOUT)
    if response.status_code not in (200, 201):
        raise FlexoError(f"Failed to put graph: {response.status_code} {response.text}")


def sparql_construct(
    config: InstanceConfig,
    token: str,
    construct_query: str,
    branch: str = MAIN_BRANCH,
) -> str:
    """Execute a SPARQL CONSTRUCT query and return Turtle.

    Parameters
    ----------
    config : InstanceConfig
        Instance configuration.
    token : str
        JWT auth token.
    construct_query : str
        SPARQL CONSTRUCT query.
    branch : str
        Branch to query (default: main).

    Returns
    -------
    str
        Constructed graph as Turtle.
    """
    url = f"{_branch_url(config, branch)}/query"
    headers = {
        **auth_headers(token),
        "Content-Type": "application/sparql-query",
        "Accept": "text/turtle",
    }

    response = requests.post(url, headers=headers, data=construct_query, timeout=HTTP_TIMEOUT)
    if response.status_code != 200:
        raise FlexoError(f"CONSTRUCT failed: {response.status_code} {response.text}")

    return response.text


def ensure_ingested_branch(
    config: InstanceConfig,
    token: str,
    source_name: str,
) -> str:
    """Ensure an ingested branch exists for a source.

    Parameters
    ----------
    config : InstanceConfig
        Instance configuration.
    token : str
        JWT auth token.
    source_name : str
        Name of the source instance (e.g., 'alice').

    Returns
    -------
    str
        Name of the ingested branch.
    """
    branch_name = ingested_branch_name(source_name)
    try:
        create_branch(config, token, branch_name)
    except FlexoError:
        pass  # Branch may already exist
    return branch_name
