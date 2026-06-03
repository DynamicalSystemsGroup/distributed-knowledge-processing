import sys
from pathlib import Path

import pytest
from rdflib import Graph

EXP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXP_DIR))

from ant_loader import load_perspective_turtle, ANT_RDF_ROOT

needs_ant_rdf = pytest.mark.skipif(
    not ANT_RDF_ROOT.exists(), reason="ant-rdf sibling repo not present"
)


@needs_ant_rdf
def test_load_architectural_has_five_characterizations():
    ttl = load_perspective_turtle("architectural")
    g = Graph()
    g.parse(data=ttl, format="turtle")
    n = list(g.query(
        "PREFIX ant: <https://w3id.org/ant#> "
        "SELECT (COUNT(?c) AS ?n) WHERE { ?c a ant:Characterization }"))
    assert int(n[0][0]) == 5


@needs_ant_rdf
def test_load_ethnographic_has_eight_characterizations():
    ttl = load_perspective_turtle("ethnographic")
    g = Graph()
    g.parse(data=ttl, format="turtle")
    n = list(g.query(
        "PREFIX ant: <https://w3id.org/ant#> "
        "SELECT (COUNT(?c) AS ?n) WHERE { ?c a ant:Characterization }"))
    assert int(n[0][0]) == 8


@needs_ant_rdf
def test_shared_actant_iri_present_in_both_readings():
    shared = "https://w3id.org/ant/cases/koi/actant/beneficiary-org-members"
    for slug in ("architectural", "ethnographic"):
        g = Graph()
        g.parse(data=load_perspective_turtle(slug), format="turtle")
        from rdflib import URIRef, Namespace
        ANT = Namespace("https://w3id.org/ant#")
        assert (URIRef(shared), None, ANT.Actant) in g


# ── Comparator (offline, fixture-based) ──────────────────────────────────────

from ant_compare import compare_perspectives, render_brief, non_collapse_report

FIXTURE = """
@prefix ant: <https://w3id.org/ant#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
# shared actant referents (one IRI each, both readings)
<urn:a/iteams> a ant:Actant ; rdfs:label "Integration teams" .
<urn:a/rcollab> a ant:Actant ; rdfs:label "Research collaborators" .
<urn:a/chief> a ant:Actant ; rdfs:label "Chief engineer" .
# architectural network + perspective
<urn:net/architectural> a ant:Network ; rdfs:label "arch net" .
<urn:persp/architectural> a ant:Perspective ; rdfs:label "Architectural" .
# ethnographic network + perspective
<urn:net/ethnographic> a ant:Network ; rdfs:label "ethno net" .
<urn:persp/ethnographic> a ant:Perspective ; rdfs:label "Ethnographic" .
# characterizations
<urn:c1> a ant:Characterization ; ant:characterizes <urn:a/iteams> ;
  ant:assignsRole ant:Mediator ; ant:invarianceCriterion "site-adaptation" ;
  ant:withinNetwork <urn:net/architectural> .
<urn:c2> a ant:Characterization ; ant:characterizes <urn:a/iteams> ;
  ant:assignsRole ant:Intermediary ; ant:invarianceCriterion "faithful-carrier" ;
  ant:withinNetwork <urn:net/ethnographic> .
<urn:c3> a ant:Characterization ; ant:characterizes <urn:a/rcollab> ;
  ant:assignsRole ant:Mediator ; ant:invarianceCriterion "doctrine" ;
  ant:withinNetwork <urn:net/architectural> .
<urn:c4> a ant:Characterization ; ant:characterizes <urn:a/rcollab> ;
  ant:assignsRole ant:Mediator ; ant:invarianceCriterion "framing" ;
  ant:withinNetwork <urn:net/ethnographic> .
<urn:c5> a ant:Characterization ; ant:characterizes <urn:a/chief> ;
  ant:assignsRole ant:Spokesperson ; ant:invarianceCriterion "doctrine-fidelity" ;
  ant:withinNetwork <urn:net/architectural> .
"""


def _result():
    return compare_perspectives(FIXTURE, persp_a="architectural", persp_b="ethnographic")


def test_divergence_detected():
    rows = {r["actant"]: r for r in _result()["actants"]}
    assert rows["urn:a/iteams"]["status"] == "diverge"


def test_convergence_detected():
    rows = {r["actant"]: r for r in _result()["actants"]}
    assert rows["urn:a/rcollab"]["status"] == "converge"


def test_single_frame_detected():
    rows = {r["actant"]: r for r in _result()["actants"]}
    assert rows["urn:a/chief"]["status"] == "single-frame"


def test_non_collapse_two_perspectives_two_networks():
    rep = non_collapse_report(FIXTURE)
    assert rep["perspective_count"] == 2
    assert rep["network_count"] == 2
    assert rep["shared_actant_dual_characterized"] is True


def test_render_brief_body_is_compiler_independent():
    b1 = render_brief(_result(), compiled_by="local")
    b2 = render_brief(_result(), compiled_by="remote")
    # bodies identical; only the header (first line) names the compiler
    assert b1.split("\n", 1)[1] == b2.split("\n", 1)[1]
    assert b1.splitlines()[0] != b2.splitlines()[0]
