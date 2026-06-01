"""Unit tests for flexo_poc.validation module.

Tests cover:
- Ontology loading
- SHACL shapes loading
- Graph validation
"""

import pytest
from rdflib import Graph, Namespace, URIRef

from flexo_poc.validation import (
    load_ontology,
    load_shapes,
    verify_graph_data,
    VerificationReport,
)


# Namespaces
DG = Namespace("http://example.org/dg/1.0/")
ENG = Namespace("http://example.org/eng/1.0/")
RDF = Namespace("http://www.w3.org/1999/02/22-rdf-syntax-ns#")
RDFS = Namespace("http://www.w3.org/2000/01/rdf-schema#")
OWL = Namespace("http://www.w3.org/2002/07/owl#")
SH = Namespace("http://www.w3.org/ns/shacl#")


class TestLoadOntology:
    """Tests for load_ontology function."""

    def test_returns_graph(self):
        """Should return an rdflib Graph."""
        ont = load_ontology()
        assert isinstance(ont, Graph)

    def test_contains_dg_classes(self):
        """Should contain dg: namespace classes."""
        ont = load_ontology()

        # Check for base grammar classes
        assert (DG.Question, RDF.type, OWL.Class) in ont
        assert (DG.Claim, RDF.type, OWL.Class) in ont
        assert (DG.Evidence, RDF.type, OWL.Class) in ont
        assert (DG.Source, RDF.type, OWL.Class) in ont

    def test_contains_eng_classes(self):
        """Should contain eng: namespace classes."""
        ont = load_ontology()

        # Check for engineering extension classes
        assert (ENG.Decision, RDF.type, OWL.Class) in ont
        assert (ENG.Assumption, RDF.type, OWL.Class) in ont

    def test_contains_dg_predicates(self):
        """Should contain dg: namespace predicates."""
        ont = load_ontology()

        # Check for base grammar predicates
        assert (DG.supports, RDF.type, OWL.ObjectProperty) in ont
        assert (DG.opposes, RDF.type, OWL.ObjectProperty) in ont
        assert (DG.informs, RDF.type, OWL.ObjectProperty) in ont

    def test_contains_eng_predicates(self):
        """Should contain eng: namespace predicates."""
        ont = load_ontology()

        # Check for engineering extension predicates
        assert (ENG.decision, RDF.type, OWL.ObjectProperty) in ont
        assert (ENG.opens, RDF.type, OWL.ObjectProperty) in ont
        assert (ENG.justification, RDF.type, OWL.ObjectProperty) in ont

    def test_discourse_node_hierarchy(self):
        """DiscourseNode should be superclass of node types."""
        ont = load_ontology()

        assert (DG.Question, RDFS.subClassOf, DG.DiscourseNode) in ont
        assert (DG.Claim, RDFS.subClassOf, DG.DiscourseNode) in ont
        assert (DG.Evidence, RDFS.subClassOf, DG.DiscourseNode) in ont


class TestLoadShapes:
    """Tests for load_shapes function."""

    def test_returns_graph(self):
        """Should return an rdflib Graph."""
        shapes = load_shapes()
        assert isinstance(shapes, Graph)

    def test_contains_node_shapes(self):
        """Should contain SHACL NodeShapes."""
        shapes = load_shapes()

        # Check for shape declarations
        shape_types = list(shapes.subjects(RDF.type, SH.NodeShape))
        assert len(shape_types) > 0

    def test_contains_question_shape(self):
        """Should contain QuestionShape."""
        shapes = load_shapes()
        assert (DG.QuestionShape, RDF.type, SH.NodeShape) in shapes

    def test_contains_claim_shape(self):
        """Should contain ClaimShape."""
        shapes = load_shapes()
        assert (DG.ClaimShape, RDF.type, SH.NodeShape) in shapes

    def test_contains_evidence_shape(self):
        """Should contain EvidenceShape."""
        shapes = load_shapes()
        assert (DG.EvidenceShape, RDF.type, SH.NodeShape) in shapes

    def test_contains_decision_shape(self):
        """Should contain DecisionShape."""
        shapes = load_shapes()
        assert (ENG.DecisionShape, RDF.type, SH.NodeShape) in shapes

    def test_contains_ingested_node_shape(self):
        """Should contain IngestedNodeShape."""
        shapes = load_shapes()
        assert (DG.IngestedNodeShape, RDF.type, SH.NodeShape) in shapes


class TestVerifyGraphData:
    """Tests for verify_graph_data function."""

    def test_returns_verification_report(self):
        """Should return a VerificationReport."""
        valid_turtle = """
@prefix dg: <http://example.org/dg/1.0/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

<http://test/q1> a dg:Question ;
    rdfs:label "TestQ" ;
    dg:content "Test question?" .
"""
        report = verify_graph_data(valid_turtle)
        assert isinstance(report, VerificationReport)

    def test_valid_question_conforms(self):
        """Valid Question should conform to shapes."""
        valid_turtle = """
@prefix dg: <http://example.org/dg/1.0/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

<http://test/q1> a dg:Question ;
    rdfs:label "TestQ" ;
    dg:content "What is the test question?" .
"""
        report = verify_graph_data(valid_turtle)
        assert report.conforms, f"Should conform: {report.report_text}"

    def test_valid_claim_conforms(self):
        """Valid Claim should conform to shapes."""
        valid_turtle = """
@prefix dg: <http://example.org/dg/1.0/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

<http://test/c1> a dg:Claim ;
    rdfs:label "TestC" ;
    dg:content "This is a test claim." .
"""
        report = verify_graph_data(valid_turtle)
        assert report.conforms, f"Should conform: {report.report_text}"

    def test_valid_evidence_with_relation_conforms(self):
        """Valid Evidence with relation should conform."""
        valid_turtle = """
@prefix dg: <http://example.org/dg/1.0/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

<http://test/c1> a dg:Claim ;
    rdfs:label "TestC" ;
    dg:content "Test claim." .

<http://test/e1> a dg:Evidence ;
    rdfs:label "TestE" ;
    dg:content "Test evidence." ;
    dg:supports <http://test/c1> .
"""
        report = verify_graph_data(valid_turtle)
        assert report.conforms, f"Should conform: {report.report_text}"

    def test_question_missing_content_fails(self):
        """Question without content should fail validation."""
        invalid_turtle = """
@prefix dg: <http://example.org/dg/1.0/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

<http://test/q1> a dg:Question ;
    rdfs:label "TestQ" .
"""
        report = verify_graph_data(invalid_turtle)
        assert not report.conforms
        assert "content" in report.report_text.lower() or "QS-1" in report.report_text

    def test_question_missing_label_fails(self):
        """Question without label should fail validation."""
        invalid_turtle = """
@prefix dg: <http://example.org/dg/1.0/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

<http://test/q1> a dg:Question ;
    dg:content "What is the test?" .
"""
        report = verify_graph_data(invalid_turtle)
        assert not report.conforms
        assert "label" in report.report_text.lower() or "QS-1" in report.report_text

    def test_evidence_without_relation_fails(self):
        """Evidence without supports/opposes/informs should fail ES-2."""
        invalid_turtle = """
@prefix dg: <http://example.org/dg/1.0/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

<http://test/e1> a dg:Evidence ;
    rdfs:label "TestE" ;
    dg:content "Orphan evidence." .
"""
        report = verify_graph_data(invalid_turtle)
        assert not report.conforms
        assert "ES-2" in report.report_text or "support" in report.report_text.lower()


class TestVerificationReport:
    """Tests for VerificationReport dataclass."""

    def test_status_conforms(self):
        """status should return 'CONFORMS' when conforms is True."""
        report = VerificationReport(
            conforms=True,
            report_text="All good",
            results_graph=Graph(),
        )
        assert report.status == "CONFORMS"

    def test_status_violations(self):
        """status should return 'VIOLATIONS FOUND' when conforms is False."""
        report = VerificationReport(
            conforms=False,
            report_text="Problems found",
            results_graph=Graph(),
        )
        assert report.status == "VIOLATIONS FOUND"

    def test_report_text_accessible(self):
        """report_text should be accessible."""
        report = VerificationReport(
            conforms=True,
            report_text="Test report text",
            results_graph=Graph(),
        )
        assert report.report_text == "Test report text"

    def test_results_graph_accessible(self):
        """results_graph should be accessible."""
        g = Graph()
        report = VerificationReport(
            conforms=True,
            report_text="",
            results_graph=g,
        )
        assert report.results_graph is g
