"""Policy declaration and export for discourse graph sharing.

This module implements:
- Policy declaration (stored in the policies branch)
- Policy-based export via SPARQL CONSTRUCT with edge-bounding
"""

from datetime import datetime, timezone
from typing import Optional

import requests

from flexo_poc.config import InstanceConfig, POLICIES_BRANCH, MAIN_BRANCH, HTTP_TIMEOUT
from flexo_poc.auth import auth_headers
from flexo_poc.operations import (
    FlexoError,
    SPARQL_PREFIXES,
    _branch_url,
)


# Discourse predicates that require edge-bounding
# (both endpoints must be in permitted set for edge to be exported)
DISCOURSE_PREDICATES = frozenset([
    "dg:supports",
    "dg:opposes",
    "dg:informs",
    "eng:decision",
    "eng:opens",
    "eng:justification",
    "eng:option",
])


def declare_sharing_policy(
    config: InstanceConfig,
    token: str,
    policy_name: str,
    grantee_uri: str,
    include_types: list[str],
    exclude_nodes: Optional[list[str]] = None,
) -> str:
    """Declare a sharing policy in the policies branch.

    Parameters
    ----------
    config : InstanceConfig
        Instance configuration.
    token : str
        JWT auth token.
    policy_name : str
        Name for the policy (e.g., 'evidence-sharing').
    grantee_uri : str
        URI of the agent being granted access.
    include_types : list[str]
        RDF types to include (e.g., ['dg:Evidence']).
    exclude_nodes : list[str], optional
        Node URIs to explicitly exclude.

    Returns
    -------
    str
        URI of the created policy.
    """
    policy_uri = config.policy_uri(policy_name)
    timestamp = datetime.now(timezone.utc).isoformat()

    # Build include type triples
    include_triples = "\n        ".join(
        f"dg:includesType {t} ;" for t in include_types
    )

    # Build exclude node triples
    exclude_triples = ""
    if exclude_nodes:
        exclude_triples = "\n        ".join(
            f"dg:excludesNode <{uri}> ;" for uri in exclude_nodes
        )

    sparql = f"""{SPARQL_PREFIXES}

INSERT DATA {{
    <{policy_uri}> a dg:SharingPolicy ;
        dg:policyName "{policy_name}" ;
        dg:grantee <{grantee_uri}> ;
        dg:sourceGraph <{config.local_graph_uri}> ;
        {include_triples}
        {exclude_triples}
        dg:created "{timestamp}"^^xsd:dateTime .
}}
"""

    url = f"{_branch_url(config, POLICIES_BRANCH)}/update"
    headers = {**auth_headers(token), "Content-Type": "application/sparql-update"}

    response = requests.post(url, headers=headers, data=sparql, timeout=HTTP_TIMEOUT)
    if response.status_code not in (200, 201, 204):
        raise FlexoError(f"Failed to declare policy: {response.status_code} {response.text}")

    return policy_uri


def get_policy(
    config: InstanceConfig,
    token: str,
    policy_name: str,
) -> dict:
    """Retrieve a policy definition from the policies branch.

    Parameters
    ----------
    config : InstanceConfig
        Instance configuration.
    token : str
        JWT auth token.
    policy_name : str
        Name of the policy to retrieve.

    Returns
    -------
    dict
        Policy definition with keys: 'uri', 'grantee', 'source_graph',
        'include_types', 'exclude_nodes'.
    """
    sparql = f"""{SPARQL_PREFIXES}

SELECT ?policy ?grantee ?sourceGraph ?includeType ?excludeNode
WHERE {{
    ?policy a dg:SharingPolicy ;
            dg:policyName "{policy_name}" ;
            dg:grantee ?grantee ;
            dg:sourceGraph ?sourceGraph .
    OPTIONAL {{ ?policy dg:includesType ?includeType }}
    OPTIONAL {{ ?policy dg:excludesNode ?excludeNode }}
}}
"""

    url = f"{_branch_url(config, POLICIES_BRANCH)}/query"
    headers = {
        **auth_headers(token),
        "Content-Type": "application/sparql-query",
        "Accept": "application/sparql-results+json",
    }

    response = requests.post(url, headers=headers, data=sparql, timeout=HTTP_TIMEOUT)
    if response.status_code != 200:
        raise FlexoError(f"Failed to get policy: {response.status_code} {response.text}")

    bindings = response.json().get("results", {}).get("bindings", [])
    if not bindings:
        raise FlexoError(f"Policy not found: {policy_name}")

    # Aggregate results (multiple rows for multiple include_types/exclude_nodes)
    policy_uri = bindings[0]["policy"]["value"]
    grantee = bindings[0]["grantee"]["value"]
    source_graph = bindings[0]["sourceGraph"]["value"]

    include_types = set()
    exclude_nodes = set()
    for row in bindings:
        if "includeType" in row:
            include_types.add(row["includeType"]["value"])
        if "excludeNode" in row:
            exclude_nodes.add(row["excludeNode"]["value"])

    return {
        "uri": policy_uri,
        "grantee": grantee,
        "source_graph": source_graph,
        "include_types": list(include_types),
        "exclude_nodes": list(exclude_nodes),
    }


def build_edge_bounded_construct(
    source_graph: str,
    include_types: list[str],
    exclude_nodes: Optional[list[str]] = None,
) -> str:
    """Build a SPARQL CONSTRUCT query with edge-bounding.

    The query ensures:
    - Only nodes of included types are exported
    - Excluded nodes are never exported
    - Edges are only exported when both endpoints are permitted

    Parameters
    ----------
    source_graph : str
        URI of the source graph to query.
    include_types : list[str]
        Full URIs of types to include.
    exclude_nodes : list[str], optional
        Full URIs of nodes to exclude.

    Returns
    -------
    str
        SPARQL CONSTRUCT query string.
    """
    # Build type filter (IN clause)
    type_list = ", ".join(f"<{t}>" for t in include_types)

    # Build exclusion filter
    exclude_filter = ""
    if exclude_nodes:
        exclude_list = ", ".join(f"<{uri}>" for uri in exclude_nodes)
        exclude_filter = f"FILTER(?node NOT IN ({exclude_list}))"

    # Build the edge-bounding filter
    # For discourse predicates, the object must also be in the permitted set
    discourse_pred_list = ", ".join(
        f"<http://example.org/{p.replace(':', '/1.0/')}>"
        for p in DISCOURSE_PREDICATES
    )

    # Reconstruct proper URIs for discourse predicates
    discourse_uris = []
    for p in DISCOURSE_PREDICATES:
        if p.startswith("dg:"):
            discourse_uris.append(f"<http://example.org/dg/1.0/{p[3:]}>")
        elif p.startswith("eng:"):
            discourse_uris.append(f"<http://example.org/eng/1.0/{p[4:]}>")
    discourse_pred_list = ", ".join(discourse_uris)

    exclude_obj_filter = ""
    if exclude_nodes:
        exclude_obj_list = ", ".join(f"<{uri}>" for uri in exclude_nodes)
        exclude_obj_filter = f"FILTER(?o NOT IN ({exclude_obj_list}))"

    # Note: Flexo branch is the graph context; no FROM clause needed
    query = f"""{SPARQL_PREFIXES}

CONSTRUCT {{
    ?node ?p ?o .
}}
WHERE {{
    # Node must be of included type
    ?node a ?type .
    FILTER(?type IN ({type_list}))

    # Node must not be excluded
    {exclude_filter}

    # Get all properties of the node
    ?node ?p ?o .

    # Edge-bounding: if predicate is a discourse relation, object must also be permitted
    FILTER(
        isLiteral(?o) ||
        ?p NOT IN ({discourse_pred_list}) ||
        EXISTS {{
            ?o a ?oType .
            FILTER(?oType IN ({type_list}))
            {exclude_obj_filter}
        }}
    )
}}
"""
    return query


def export_policy(
    config: InstanceConfig,
    token: str,
    policy_name: str,
) -> tuple[str, str]:
    """Export RDF based on a declared policy.

    Parameters
    ----------
    config : InstanceConfig
        Instance configuration.
    token : str
        JWT auth token.
    policy_name : str
        Name of the policy to execute.

    Returns
    -------
    tuple[str, str]
        (exported_turtle, sparql_query) - the exported RDF and the query used.
    """
    # Get policy definition
    policy = get_policy(config, token, policy_name)

    # Build CONSTRUCT query
    construct_query = build_edge_bounded_construct(
        source_graph=policy["source_graph"],
        include_types=policy["include_types"],
        exclude_nodes=policy["exclude_nodes"],
    )

    # Execute CONSTRUCT
    url = f"{_branch_url(config, MAIN_BRANCH)}/query"
    headers = {
        **auth_headers(token),
        "Content-Type": "application/sparql-query",
        "Accept": "text/turtle",
    }

    response = requests.post(url, headers=headers, data=construct_query, timeout=HTTP_TIMEOUT)
    if response.status_code != 200:
        raise FlexoError(f"Export failed: {response.status_code} {response.text}")

    return response.text, construct_query
