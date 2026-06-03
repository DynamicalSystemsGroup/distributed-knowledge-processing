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
