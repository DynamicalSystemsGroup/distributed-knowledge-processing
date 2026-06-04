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


# Namespace bases used by sharing profiles
DG_NS = "http://example.org/dg/1.0/"
ANT_NS = "https://w3id.org/ant#"

# A sharing profile is a dict of the four projection fields. `edge_predicates=None`
# means "use the default discourse bounding"; `[]` means "no edge-bounding".
DISCOURSE_EVIDENCE_PROFILE = {
    "include_types": [f"{DG_NS}Evidence"],
    "stub_types": [],
    "edge_predicates": None,
}

# Comparison projection for the ant-rdf material-semiotics ontology: share the
# perspective-scoped structure needed to compile a cross-reading comparison
# (perspective, network, translation + moments, characterizations) in full, while
# exporting actants and practices as stubs (rdf:type + rdfs:label only) so that no
# actant description prose leaves the source instance.
ANT_COMPARISON_PROFILE = {
    "include_types": [
        f"{ANT_NS}Characterization",
        f"{ANT_NS}Network",
        f"{ANT_NS}Translation",
        f"{ANT_NS}Problematization",
        f"{ANT_NS}Interessement",
        f"{ANT_NS}Enrolment",
        f"{ANT_NS}Mobilization",
        f"{ANT_NS}Perspective",
    ],
    "stub_types": [f"{ANT_NS}Actant", f"{ANT_NS}Practice"],
    "edge_predicates": [],
}


def _term(t: str) -> str:
    """Render an RDF term for SPARQL: wrap full URIs in <>, leave prefixed names as-is."""
    return f"<{t}>" if t.startswith(("http://", "https://", "urn:")) else t


def declare_sharing_policy(
    config: InstanceConfig,
    token: str,
    policy_name: str,
    grantee_uri: str,
    include_types: list[str],
    exclude_nodes: Optional[list[str]] = None,
    edge_predicates: Optional[list[str]] = None,
    stub_types: Optional[list[str]] = None,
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
        RDF types to export in full. Pass full URIs (recommended); prefixed names
        work only for prefixes declared in SPARQL_PREFIXES (dg:, eng:, etc.) — other
        vocabularies (e.g. ant:) must be passed as full URIs.
    exclude_nodes : list[str], optional
        Node URIs to explicitly exclude.
    edge_predicates : list[str], optional
        Relations subject to edge-bounding. None => default discourse bounding;
        [] => bounding explicitly disabled (persisted as dg:edgeBounding "none").
    stub_types : list[str], optional
        Types to export as stubs (rdf:type + rdfs:label only).

    Returns
    -------
    str
        URI of the created policy.
    """
    policy_uri = config.policy_uri(policy_name)
    timestamp = datetime.now(timezone.utc).isoformat()

    # Build include type triples
    include_triples = "\n        ".join(
        f"dg:includesType {_term(t)} ;" for t in include_types
    )

    # Build exclude node triples
    exclude_triples = ""
    if exclude_nodes:
        exclude_triples = "\n        ".join(
            f"dg:excludesNode <{uri}> ;" for uri in exclude_nodes
        )

    # Build stub type triples
    stub_triples = ""
    if stub_types:
        stub_triples = "\n        ".join(
            f"dg:stubType {_term(t)} ;" for t in stub_types
        )

    # Edge-bounding: persist explicit predicates, or a "none" marker, or nothing
    # (nothing => the default discourse predicate set is used at export time).
    edge_triples = ""
    edge_bounding_triple = ""
    if edge_predicates is None:
        pass
    elif len(edge_predicates) == 0:
        edge_bounding_triple = 'dg:edgeBounding "none" ;'
    else:
        edge_triples = "\n        ".join(
            f"dg:edgePredicate {_term(p)} ;" for p in edge_predicates
        )

    sparql = f"""{SPARQL_PREFIXES}

INSERT DATA {{
    <{policy_uri}> a dg:SharingPolicy ;
        dg:policyName "{policy_name}" ;
        dg:grantee <{grantee_uri}> ;
        dg:sourceGraph <{config.local_graph_uri}> ;
        {include_triples}
        {exclude_triples}
        {stub_triples}
        {edge_triples}
        {edge_bounding_triple}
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

SELECT ?policy ?grantee ?sourceGraph ?includeType ?excludeNode ?stubType ?edgePred ?edgeBounding
WHERE {{
    ?policy a dg:SharingPolicy ;
            dg:policyName "{policy_name}" ;
            dg:grantee ?grantee ;
            dg:sourceGraph ?sourceGraph .
    OPTIONAL {{ ?policy dg:includesType ?includeType }}
    OPTIONAL {{ ?policy dg:excludesNode ?excludeNode }}
    OPTIONAL {{ ?policy dg:stubType ?stubType }}
    OPTIONAL {{ ?policy dg:edgePredicate ?edgePred }}
    OPTIONAL {{ ?policy dg:edgeBounding ?edgeBounding }}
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
    stub_types = set()
    edge_predicates = set()
    edge_bounding = None
    for row in bindings:
        if "includeType" in row:
            include_types.add(row["includeType"]["value"])
        if "excludeNode" in row:
            exclude_nodes.add(row["excludeNode"]["value"])
        if "stubType" in row:
            stub_types.add(row["stubType"]["value"])
        if "edgePred" in row:
            edge_predicates.add(row["edgePred"]["value"])
        if "edgeBounding" in row:
            edge_bounding = row["edgeBounding"]["value"]

    return {
        "uri": policy_uri,
        "grantee": grantee,
        "source_graph": source_graph,
        "include_types": list(include_types),
        "exclude_nodes": list(exclude_nodes),
        "stub_types": list(stub_types),
        "edge_predicates": list(edge_predicates),
        "edge_bounding": edge_bounding,
    }


def _discourse_predicate_uris() -> list[str]:
    """Expand the prefixed DISCOURSE_PREDICATES to full URIs (back-compat default)."""
    uris = []
    for p in DISCOURSE_PREDICATES:
        if p.startswith("dg:"):
            uris.append(f"http://example.org/dg/1.0/{p[3:]}")
        elif p.startswith("eng:"):
            uris.append(f"http://example.org/eng/1.0/{p[4:]}")
    return uris


def build_edge_bounded_construct(
    source_graph: str,
    include_types: list[str],
    exclude_nodes: Optional[list[str]] = None,
    edge_predicates: Optional[list[str]] = None,
    stub_types: Optional[list[str]] = None,
) -> str:
    """Build a SPARQL CONSTRUCT projection over a source branch.

    - include_types : full export (all non-bounded props), edge-bounded on edge_predicates.
    - stub_types    : export only rdf:type + rdfs:label (identity, no payload/prose).
    - edge_predicates : relations subject to edge-bounding (object must also be permitted).
                        Defaults to the discourse predicate set; pass [] to disable bounding.
    - exclude_nodes : node URIs never exported.

    Permitted set (for edge-bounding) = instances of include_types ∪ stub_types − exclude_nodes.

    Parameters
    ----------
    source_graph : str
        URI of the source graph (informational; Flexo uses the branch as context).
    include_types : list[str]
        Full URIs of types to export in full.
    exclude_nodes : list[str], optional
        Full URIs of nodes to exclude.
    edge_predicates : list[str], optional
        Full URIs of relations to edge-bound. None => discourse default; [] => no bounding.
    stub_types : list[str], optional
        Full URIs of types to export as stubs (rdf:type + rdfs:label only).

    Returns
    -------
    str
        SPARQL CONSTRUCT query string.
    """
    exclude_nodes = exclude_nodes or []
    stub_types = stub_types or []
    if edge_predicates is None:
        edge_predicates = _discourse_predicate_uris()

    include_list = ", ".join(f"<{t}>" for t in include_types)
    permitted_list = ", ".join(f"<{t}>" for t in (include_types + stub_types))
    edge_pred_list = ", ".join(f"<{p}>" for p in edge_predicates)

    exclude_filter = ""
    exclude_obj_filter = ""
    if exclude_nodes:
        excl = ", ".join(f"<{u}>" for u in exclude_nodes)
        exclude_filter = f"FILTER(?node NOT IN ({excl}))"
        exclude_obj_filter = f"FILTER(?o NOT IN ({excl}))"

    if edge_pred_list:
        edge_filter = f"""FILTER(
        isLiteral(?o) ||
        ?p NOT IN ({edge_pred_list}) ||
        EXISTS {{
            ?o a ?oType .
            FILTER(?oType IN ({permitted_list}))
            {exclude_obj_filter}
        }}
    )"""
    else:
        edge_filter = ""

    where = f"""    {{
        ?node a ?type .
        FILTER(?type IN ({include_list}))
        {exclude_filter}
        ?node ?p ?o .
        {edge_filter}
    }}"""

    if stub_types:
        stub_list = ", ".join(f"<{t}>" for t in stub_types)
        where += f""" UNION
    {{
        ?node a ?stubType .
        FILTER(?stubType IN ({stub_list}))
        {exclude_filter}
        ?node ?p ?o .
        FILTER(?p IN (rdf:type, rdfs:label))
    }}"""

    return f"""{SPARQL_PREFIXES}

CONSTRUCT {{
    ?node ?p ?o .
}}
WHERE {{
{where}
}}
"""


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

    # Resolve edge-bounding: explicit "none" marker disables it; stored predicates
    # are used as-is; otherwise (nothing stored) fall back to the discourse default.
    if policy.get("edge_bounding") == "none":
        edge_predicates_arg = []
    elif policy["edge_predicates"]:
        edge_predicates_arg = policy["edge_predicates"]
    else:
        edge_predicates_arg = None

    # Build CONSTRUCT query
    construct_query = build_edge_bounded_construct(
        source_graph=policy["source_graph"],
        include_types=policy["include_types"],
        exclude_nodes=policy["exclude_nodes"],
        edge_predicates=edge_predicates_arg,
        stub_types=policy["stub_types"],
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
