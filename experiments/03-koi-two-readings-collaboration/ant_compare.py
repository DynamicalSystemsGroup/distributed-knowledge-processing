"""Compare two ANT readings from a merged graph, keyed on shared actant IRIs.

The seam: actants are common referents (shared IRIs); the divergent readings live in
perspective-scoped characterizations grouped by ant:withinNetwork. Nothing here mutates
the source ontology/data; it only reads.
"""
from rdflib import Graph, Namespace
from rdflib.namespace import RDF

ANT = Namespace("https://w3id.org/ant#")


def _role_local(uri: str) -> str:
    """Local name of a role IRI (…#Mediator -> Mediator)."""
    return uri.rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def _load(*turtles: str) -> Graph:
    """Parse one or more Turtle strings into a single rdflib Graph.

    Shared IRIs across the inputs coincide as the same node (the seam); the readings
    remain distinguishable via their perspective-scoped characterizations.
    """
    g = Graph()
    for t in turtles:
        if t and t.strip():
            g.parse(data=t, format="turtle")
    return g


def compare_perspectives(*turtles, persp_a="architectural", persp_b="ethnographic"):
    """Return the actant pivot across two readings.

    persp_a / persp_b are the network-slug suffixes that identify each reading
    (…/network/<slug>). A characterization belongs to a reading iff its
    ant:withinNetwork IRI ends with that slug.

    Returns {'actants': [ {actant, label, roles_a, roles_b, status} ... ], ...}
    sorted by actant IRI. status ∈ {converge, diverge, single-frame}.
    """
    g = _load(*turtles)
    q = """
    PREFIX ant: <https://w3id.org/ant#>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    SELECT ?actant ?label ?role ?net WHERE {
      ?c a ant:Characterization ;
         ant:characterizes ?actant ;
         ant:assignsRole ?role ;
         ant:withinNetwork ?net .
      OPTIONAL { ?actant rdfs:label ?label }
    }
    """
    by_actant = {}
    for row in g.query(q):
        actant = str(row.actant)
        net = str(row.net)
        if net.endswith(persp_a):
            side = "a"
        elif net.endswith(persp_b):
            side = "b"
        else:
            continue
        entry = by_actant.setdefault(actant, {
            "actant": actant, "label": "", "roles_a": set(), "roles_b": set(),
        })
        if row.label and not entry["label"]:
            entry["label"] = str(row.label)
        entry[f"roles_{side}"].add(_role_local(str(row.role)))

    actants = []
    for a, e in by_actant.items():
        ra, rb = e["roles_a"], e["roles_b"]
        if ra and rb:
            status = "converge" if ra == rb else "diverge"
        else:
            status = "single-frame"
        actants.append({
            "actant": a, "label": e["label"],
            "roles_a": sorted(ra), "roles_b": sorted(rb), "status": status,
        })
    actants.sort(key=lambda r: r["actant"])
    return {"actants": actants, "persp_a": persp_a, "persp_b": persp_b}


def non_collapse_report(*turtles):
    """Assert the readings stayed distinct in the merged graph."""
    g = _load(*turtles)
    perspectives = set(g.subjects(RDF.type, ANT.Perspective))
    networks = set(g.subjects(RDF.type, ANT.Network))
    dual_q = """
    PREFIX ant: <https://w3id.org/ant#>
    SELECT ?actant (COUNT(DISTINCT ?net) AS ?n) WHERE {
      ?c a ant:Characterization ; ant:characterizes ?actant ; ant:withinNetwork ?net .
    } GROUP BY ?actant HAVING (COUNT(DISTINCT ?net) >= 2)
    """
    dual = len(list(g.query(dual_q))) > 0
    return {
        "perspective_count": len(perspectives),
        "network_count": len(networks),
        "shared_actant_dual_characterized": dual,
    }


def render_brief(result, compiled_by="local"):
    """Render a deterministic comparison brief.

    The first line names the compiler; the body below it is identical regardless of
    which side compiled it (so two independently-compiled briefs have equal bodies).
    """
    a_label = result["persp_a"]
    b_label = result["persp_b"]
    lines = [f"<!-- compiled-by: {compiled_by} -->"]
    lines.append(f"# koi — comparative analysis ({a_label} × {b_label})\n")
    lines.append("## Actants characterized across perspectives\n")
    lines.append(f"| Actant | {a_label} role | {b_label} role | Status |")
    lines.append("| --- | --- | --- | --- |")
    for r in result["actants"]:
        a = ", ".join(r["roles_a"]) or "—"
        b = ", ".join(r["roles_b"]) or "—"
        label = r["label"] or r["actant"].rsplit("/", 1)[-1]
        lines.append(f"| {label} | {a} | {b} | **{r['status']}** |")
    return "\n".join(lines) + "\n"
