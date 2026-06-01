"""Unit tests for flexo_poc.sharing module.

Tests cover:
- Provenance triple injection
- IngestedNode type addition
- Source attribution
"""

import pytest
from rdflib import Graph, URIRef, Namespace

from flexo_poc.sharing import add_provenance_triples


# Namespaces for verification
DG = Namespace("http://example.org/dg/1.0/")
PROV = Namespace("http://www.w3.org/ns/prov#")
RDF = Namespace("http://www.w3.org/1999/02/22-rdf-syntax-ns#")
XSD = Namespace("http://www.w3.org/2001/XMLSchema#")


class TestAddProvenanceTriples:
    """Tests for add_provenance_triples function."""

    def test_returns_string(self, sample_turtle: str):
        """Should return a Turtle string."""
        result = add_provenance_triples(
            sample_turtle,
            "http://alice.example.org/agent"
        )
        assert isinstance(result, str)

    def test_result_is_valid_turtle(self, sample_turtle: str):
        """Result should be parseable as Turtle."""
        result = add_provenance_triples(
            sample_turtle,
            "http://alice.example.org/agent"
        )
        g = Graph()
        g.parse(data=result, format="turtle")
        assert len(g) > 0

    def test_adds_ingested_node_type(self, sample_turtle: str):
        """Should add dg:IngestedNode type to each subject."""
        result = add_provenance_triples(
            sample_turtle,
            "http://alice.example.org/agent"
        )
        g = Graph()
        g.parse(data=result, format="turtle")

        # Check that IngestedNode type is present
        ingested_node_triples = list(g.triples((None, RDF.type, DG.IngestedNode)))
        assert len(ingested_node_triples) >= 1

    def test_adds_was_attributed_to(self, sample_turtle: str):
        """Should add prov:wasAttributedTo to each subject."""
        source_agent = "http://alice.example.org/agent"
        result = add_provenance_triples(sample_turtle, source_agent)

        g = Graph()
        g.parse(data=result, format="turtle")

        # Check that wasAttributedTo is present
        attribution_triples = list(g.triples((None, PROV.wasAttributedTo, None)))
        assert len(attribution_triples) >= 1

        # Check that it points to the correct agent
        for s, p, o in attribution_triples:
            assert str(o) == source_agent

    def test_adds_ingested_at_timestamp(self, sample_turtle: str):
        """Should add dg:ingestedAt timestamp to each subject."""
        result = add_provenance_triples(
            sample_turtle,
            "http://alice.example.org/agent"
        )
        g = Graph()
        g.parse(data=result, format="turtle")

        # Check that ingestedAt is present
        timestamp_triples = list(g.triples((None, DG.ingestedAt, None)))
        assert len(timestamp_triples) >= 1

        # Check that timestamp has dateTime datatype
        for s, p, o in timestamp_triples:
            assert o.datatype == XSD.dateTime

    def test_preserves_original_content(self, sample_turtle: str):
        """Should preserve all original triples."""
        result = add_provenance_triples(
            sample_turtle,
            "http://alice.example.org/agent"
        )

        original = Graph()
        original.parse(data=sample_turtle, format="turtle")

        augmented = Graph()
        augmented.parse(data=result, format="turtle")

        # All original triples should be in the result
        for triple in original:
            assert triple in augmented

    def test_handles_multiple_subjects(self, sample_turtle: str):
        """Should add provenance to all subjects in the graph."""
        result = add_provenance_triples(
            sample_turtle,
            "http://alice.example.org/agent"
        )
        g = Graph()
        g.parse(data=result, format="turtle")

        # Sample turtle has 2 evidence nodes
        e1 = URIRef("http://alice.example.org/node/evidence-e1")
        e2 = URIRef("http://alice.example.org/node/evidence-e2")

        # Both should have IngestedNode type
        assert (e1, RDF.type, DG.IngestedNode) in g
        assert (e2, RDF.type, DG.IngestedNode) in g

        # Both should have wasAttributedTo
        source = URIRef("http://alice.example.org/agent")
        assert (e1, PROV.wasAttributedTo, source) in g
        assert (e2, PROV.wasAttributedTo, source) in g

    def test_handles_empty_graph(self):
        """Should handle empty input gracefully."""
        empty_turtle = """
@prefix dg: <http://example.org/dg/1.0/> .
"""
        result = add_provenance_triples(
            empty_turtle,
            "http://alice.example.org/agent"
        )
        g = Graph()
        g.parse(data=result, format="turtle")
        # Should not crash, may have 0 subjects

    def test_different_source_agents(self, sample_turtle: str):
        """Should correctly attribute to different source agents."""
        result_alice = add_provenance_triples(
            sample_turtle,
            "http://alice.example.org/agent"
        )
        result_bob = add_provenance_triples(
            sample_turtle,
            "http://bob.example.org/agent"
        )

        g_alice = Graph()
        g_alice.parse(data=result_alice, format="turtle")

        g_bob = Graph()
        g_bob.parse(data=result_bob, format="turtle")

        # Alice's result should attribute to Alice
        alice_agent = URIRef("http://alice.example.org/agent")
        assert any(o == alice_agent for s, p, o in g_alice.triples((None, PROV.wasAttributedTo, None)))

        # Bob's result should attribute to Bob
        bob_agent = URIRef("http://bob.example.org/agent")
        assert any(o == bob_agent for s, p, o in g_bob.triples((None, PROV.wasAttributedTo, None)))


class TestProvenanceIntegrity:
    """Tests verifying provenance data integrity."""

    def test_timestamp_is_recent(self, sample_turtle: str):
        """Timestamp should be close to current time."""
        from datetime import datetime, timezone, timedelta

        result = add_provenance_triples(
            sample_turtle,
            "http://alice.example.org/agent"
        )
        g = Graph()
        g.parse(data=result, format="turtle")

        for s, p, o in g.triples((None, DG.ingestedAt, None)):
            timestamp_str = str(o)
            # Parse ISO format timestamp
            ts = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
            now = datetime.now(timezone.utc)
            # Should be within last minute
            assert abs((now - ts).total_seconds()) < 60

    def test_original_types_preserved(self, sample_turtle: str):
        """Original rdf:type values should be preserved."""
        result = add_provenance_triples(
            sample_turtle,
            "http://alice.example.org/agent"
        )
        g = Graph()
        g.parse(data=result, format="turtle")

        e1 = URIRef("http://alice.example.org/node/evidence-e1")

        # Should have BOTH dg:Evidence AND dg:IngestedNode
        types = list(g.objects(e1, RDF.type))
        type_strs = [str(t) for t in types]

        assert "http://example.org/dg/1.0/Evidence" in type_strs
        assert "http://example.org/dg/1.0/IngestedNode" in type_strs
