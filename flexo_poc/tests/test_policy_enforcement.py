"""Policy enforcement tests for flexo_poc module.

These tests verify that:
- Allowed information is properly retrieved and shared
- Disallowed information is properly excluded

Tests cover:
- Policy-based export with include_types
- Policy-based export with exclude_nodes
- Edge-bounding (edges to excluded nodes are dropped)
- Provenance tracking on ingested data

These tests require Flexo instances to be running.
"""

import pytest
from rdflib import Graph, Namespace, URIRef

from flexo_poc.config import (
    InstanceConfig,
    ALICE_CONFIG,
    BOB_CONFIG,
    MAIN_BRANCH,
    ingested_branch_name,
)
from flexo_poc.auth import get_token
from flexo_poc.operations import (
    setup_instance,
    add_node,
    add_edge,
    get_graph,
    put_graph,
    sparql_construct,
    generate_node_id,
    ensure_ingested_branch,
)
from flexo_poc.policy import (
    build_edge_bounded_construct,
)
from flexo_poc.sharing import add_provenance_triples
from flexo_poc.orchestrator import PolycentricOrchestrator

from flexo_poc.tests.conftest import requires_flexo


# Namespaces
DG = Namespace("http://example.org/dg/1.0/")
ENG = Namespace("http://example.org/eng/1.0/")
PROV = Namespace("http://www.w3.org/ns/prov#")
RDF = Namespace("http://www.w3.org/1999/02/22-rdf-syntax-ns#")
RDFS = Namespace("http://www.w3.org/2000/01/rdf-schema#")


@requires_flexo
class TestPolicyIncludeTypes:
    """Tests verifying include_types policy enforcement."""

    def test_include_evidence_exports_evidence(self, authenticated_orchestrator: PolycentricOrchestrator):
        """Evidence nodes should be exported when included in policy."""
        orch = authenticated_orchestrator
        orch.setup_all()

        # Create evidence node
        evidence_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Evidence",
            "AllowedEvidence",
            "This evidence should be exported.",
        )

        # Build export query that includes Evidence
        query = build_edge_bounded_construct(
            source_graph=orch.alice_config.local_graph_uri,
            include_types=["http://example.org/dg/1.0/Evidence"],
        )

        # Execute export
        exported_turtle = sparql_construct(
            orch.alice_config, orch.alice_token, query
        )

        # Verify evidence is in export
        g = Graph()
        g.parse(data=exported_turtle, format="turtle")

        evidence_ref = URIRef(evidence_uri)
        assert (evidence_ref, RDF.type, DG.Evidence) in g
        assert "AllowedEvidence" in exported_turtle

    def test_exclude_questions_when_not_in_types(self, authenticated_orchestrator: PolycentricOrchestrator):
        """Question nodes should NOT be exported when not included in policy."""
        orch = authenticated_orchestrator
        orch.setup_all()

        # Create question and evidence
        question_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Question",
            "ExcludedQuestion",
            "This question should NOT be exported.",
        )
        evidence_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Evidence",
            "IncludedEvidence",
            "This evidence should be exported.",
        )

        # Build export query that ONLY includes Evidence (not Question)
        query = build_edge_bounded_construct(
            source_graph=orch.alice_config.local_graph_uri,
            include_types=["http://example.org/dg/1.0/Evidence"],
        )

        # Execute export
        exported_turtle = sparql_construct(
            orch.alice_config, orch.alice_token, query
        )

        # Verify: evidence IS in export, question is NOT
        g = Graph()
        g.parse(data=exported_turtle, format="turtle")

        evidence_ref = URIRef(evidence_uri)
        question_ref = URIRef(question_uri)

        assert (evidence_ref, RDF.type, DG.Evidence) in g
        assert (question_ref, RDF.type, DG.Question) not in g
        assert "ExcludedQuestion" not in exported_turtle


@requires_flexo
class TestPolicyExcludeNodes:
    """Tests verifying exclude_nodes policy enforcement."""

    def test_excluded_node_not_exported(self, authenticated_orchestrator: PolycentricOrchestrator):
        """Explicitly excluded nodes should NOT be exported."""
        orch = authenticated_orchestrator
        orch.setup_all()

        # Create two evidence nodes
        public_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Evidence",
            "PublicEvidence",
            "This evidence IS public.",
        )
        private_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Evidence",
            "PrivateEvidence",
            "This evidence is PRIVATE.",
        )

        # Build export query that excludes the private node
        query = build_edge_bounded_construct(
            source_graph=orch.alice_config.local_graph_uri,
            include_types=["http://example.org/dg/1.0/Evidence"],
            exclude_nodes=[private_uri],
        )

        # Execute export
        exported_turtle = sparql_construct(
            orch.alice_config, orch.alice_token, query
        )

        # Verify: public IS in export, private is NOT
        g = Graph()
        g.parse(data=exported_turtle, format="turtle")

        public_ref = URIRef(public_uri)
        private_ref = URIRef(private_uri)

        assert (public_ref, RDF.type, DG.Evidence) in g
        assert (private_ref, RDF.type, DG.Evidence) not in g

        assert "PublicEvidence" in exported_turtle
        assert "PrivateEvidence" not in exported_turtle

    def test_multiple_excluded_nodes(self, authenticated_orchestrator: PolycentricOrchestrator):
        """Multiple excluded nodes should all be filtered out."""
        orch = authenticated_orchestrator
        orch.setup_all()

        # Create three evidence nodes
        public_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Evidence",
            "MultiPublic",
            "Public evidence.",
        )
        private1_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Evidence",
            "MultiPrivate1",
            "Private evidence 1.",
        )
        private2_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Evidence",
            "MultiPrivate2",
            "Private evidence 2.",
        )

        # Build export query that excludes both private nodes
        query = build_edge_bounded_construct(
            source_graph=orch.alice_config.local_graph_uri,
            include_types=["http://example.org/dg/1.0/Evidence"],
            exclude_nodes=[private1_uri, private2_uri],
        )

        # Execute export
        exported_turtle = sparql_construct(
            orch.alice_config, orch.alice_token, query
        )

        # Verify: public is in, privates are out
        assert "MultiPublic" in exported_turtle
        assert "MultiPrivate1" not in exported_turtle
        assert "MultiPrivate2" not in exported_turtle


@requires_flexo
class TestEdgeBounding:
    """Tests verifying edge-bounding logic."""

    def test_edge_to_allowed_node_included(self, authenticated_orchestrator: PolycentricOrchestrator):
        """Edges pointing to allowed nodes should be included."""
        orch = authenticated_orchestrator
        orch.setup_all()

        # Create claim and evidence that supports it
        claim_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Claim",
            "AllowedClaim",
            "A claim that is allowed.",
        )
        evidence_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Evidence",
            "SupportingEvidence",
            "Evidence supporting the claim.",
        )
        add_edge(
            orch.alice_config, orch.alice_token,
            evidence_uri, "dg:supports", claim_uri
        )

        # Export both Evidence and Claim
        query = build_edge_bounded_construct(
            source_graph=orch.alice_config.local_graph_uri,
            include_types=[
                "http://example.org/dg/1.0/Evidence",
                "http://example.org/dg/1.0/Claim",
            ],
        )

        exported_turtle = sparql_construct(
            orch.alice_config, orch.alice_token, query
        )

        # Verify: the dg:supports edge should be present
        g = Graph()
        g.parse(data=exported_turtle, format="turtle")

        evidence_ref = URIRef(evidence_uri)
        claim_ref = URIRef(claim_uri)

        assert (evidence_ref, DG.supports, claim_ref) in g

    def test_edge_to_excluded_node_dropped(self, authenticated_orchestrator: PolycentricOrchestrator):
        """Edges pointing to excluded nodes should be dropped."""
        orch = authenticated_orchestrator
        orch.setup_all()

        # Create evidence pointing to an excluded claim
        excluded_claim_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Claim",
            "ExcludedClaim",
            "This claim is excluded.",
        )
        evidence_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Evidence",
            "EdgeBoundEvidence",
            "Evidence that points to excluded claim.",
        )
        add_edge(
            orch.alice_config, orch.alice_token,
            evidence_uri, "dg:supports", excluded_claim_uri
        )

        # Export only Evidence (Claim type not included)
        query = build_edge_bounded_construct(
            source_graph=orch.alice_config.local_graph_uri,
            include_types=["http://example.org/dg/1.0/Evidence"],
        )

        exported_turtle = sparql_construct(
            orch.alice_config, orch.alice_token, query
        )

        # Verify: evidence node is present, but edge to excluded claim is NOT
        g = Graph()
        g.parse(data=exported_turtle, format="turtle")

        evidence_ref = URIRef(evidence_uri)
        excluded_claim_ref = URIRef(excluded_claim_uri)

        # Evidence should be there
        assert (evidence_ref, RDF.type, DG.Evidence) in g

        # But edge should NOT be there (because claim is not in permitted types)
        assert (evidence_ref, DG.supports, excluded_claim_ref) not in g

    def test_edge_to_explicitly_excluded_node_dropped(self, authenticated_orchestrator: PolycentricOrchestrator):
        """Edges to explicitly excluded nodes should be dropped even if type is allowed."""
        orch = authenticated_orchestrator
        orch.setup_all()

        # Create two claims - one allowed, one excluded
        allowed_claim_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Claim",
            "AllowedClaimEdge",
            "This claim is allowed.",
        )
        excluded_claim_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Claim",
            "ExcludedClaimEdge",
            "This claim is explicitly excluded.",
        )

        # Evidence points to both claims
        evidence_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Evidence",
            "MultiEdgeEvidence",
            "Evidence with two edges.",
        )
        add_edge(
            orch.alice_config, orch.alice_token,
            evidence_uri, "dg:supports", allowed_claim_uri
        )
        add_edge(
            orch.alice_config, orch.alice_token,
            evidence_uri, "dg:supports", excluded_claim_uri
        )

        # Export Evidence and Claim, but exclude one specific claim
        query = build_edge_bounded_construct(
            source_graph=orch.alice_config.local_graph_uri,
            include_types=[
                "http://example.org/dg/1.0/Evidence",
                "http://example.org/dg/1.0/Claim",
            ],
            exclude_nodes=[excluded_claim_uri],
        )

        exported_turtle = sparql_construct(
            orch.alice_config, orch.alice_token, query
        )

        g = Graph()
        g.parse(data=exported_turtle, format="turtle")

        evidence_ref = URIRef(evidence_uri)
        allowed_ref = URIRef(allowed_claim_uri)
        excluded_ref = URIRef(excluded_claim_uri)

        # Edge to allowed claim SHOULD be there
        assert (evidence_ref, DG.supports, allowed_ref) in g

        # Edge to excluded claim should NOT be there
        assert (evidence_ref, DG.supports, excluded_ref) not in g


@requires_flexo
class TestProvenanceOnIngest:
    """Tests verifying provenance is added during ingestion."""

    def test_ingested_node_gets_provenance(self, authenticated_orchestrator: PolycentricOrchestrator):
        """Ingested data should have provenance triples added."""
        orch = authenticated_orchestrator
        orch.setup_all()

        # Create sample export from Alice
        sample_turtle = """
@prefix dg: <http://example.org/dg/1.0/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

<http://alice.example.org/node/evidence-prov1> a dg:Evidence ;
    rdfs:label "ProvenanceTest" ;
    dg:content "Evidence for provenance test." .
"""
        # Add provenance (simulating ingestion at Bob)
        augmented = add_provenance_triples(
            sample_turtle,
            orch.alice_config.agent_uri,
        )

        g = Graph()
        g.parse(data=augmented, format="turtle")

        evidence_ref = URIRef("http://alice.example.org/node/evidence-prov1")
        alice_agent = URIRef(orch.alice_config.agent_uri)

        # Should have IngestedNode type
        assert (evidence_ref, RDF.type, DG.IngestedNode) in g

        # Should have prov:wasAttributedTo
        assert (evidence_ref, PROV.wasAttributedTo, alice_agent) in g

        # Should have dg:ingestedAt timestamp
        timestamps = list(g.objects(evidence_ref, DG.ingestedAt))
        assert len(timestamps) == 1

    def test_original_type_preserved_after_provenance(self, authenticated_orchestrator: PolycentricOrchestrator):
        """Original rdf:type should be preserved alongside IngestedNode."""
        orch = authenticated_orchestrator

        sample_turtle = """
@prefix dg: <http://example.org/dg/1.0/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

<http://alice.example.org/node/evidence-type1> a dg:Evidence ;
    rdfs:label "TypePreserve" ;
    dg:content "Test type preservation." .
"""
        augmented = add_provenance_triples(
            sample_turtle,
            orch.alice_config.agent_uri,
        )

        g = Graph()
        g.parse(data=augmented, format="turtle")

        evidence_ref = URIRef("http://alice.example.org/node/evidence-type1")

        types = list(g.objects(evidence_ref, RDF.type))
        type_strs = [str(t) for t in types]

        # Should have BOTH types
        assert "http://example.org/dg/1.0/Evidence" in type_strs
        assert "http://example.org/dg/1.0/IngestedNode" in type_strs


@requires_flexo
class TestEndToEndSharing:
    """End-to-end tests for the complete sharing workflow."""

    def test_share_allowed_retrieve_disallowed_excluded(self, authenticated_orchestrator: PolycentricOrchestrator):
        """
        Full integration test:
        - Alice creates public and private evidence
        - Alice exports with policy (excludes private)
        - Bob ingests
        - Verify: Bob has public, NOT private
        """
        orch = authenticated_orchestrator
        orch.setup_all()

        # Create unique IDs for this test
        test_id = generate_node_id()

        # Alice creates public and private evidence
        public_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Evidence",
            f"E2E-Public-{test_id}",
            "This is public evidence for E2E test.",
        )
        private_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Evidence",
            f"E2E-Private-{test_id}",
            "This is PRIVATE evidence for E2E test.",
        )

        # Alice exports with policy excluding private
        query = build_edge_bounded_construct(
            source_graph=orch.alice_config.local_graph_uri,
            include_types=["http://example.org/dg/1.0/Evidence"],
            exclude_nodes=[private_uri],
        )
        exported = sparql_construct(orch.alice_config, orch.alice_token, query)

        # Add provenance
        augmented = add_provenance_triples(exported, orch.alice_config.agent_uri)

        # Bob ingests
        ingested_branch = ensure_ingested_branch(
            orch.bob_config, orch.bob_token, "alice"
        )
        put_graph(orch.bob_config, orch.bob_token, augmented, branch=ingested_branch)

        # Verify: get Bob's ingested branch
        bob_ingested = get_graph(orch.bob_config, orch.bob_token, branch=ingested_branch)

        # Public evidence SHOULD be present
        assert f"E2E-Public-{test_id}" in bob_ingested

        # Private evidence should NOT be present
        assert f"E2E-Private-{test_id}" not in bob_ingested
        assert private_uri not in bob_ingested

    def test_share_preserves_discourse_edges(self, authenticated_orchestrator: PolycentricOrchestrator):
        """
        Test that discourse edges between allowed nodes are preserved.
        """
        orch = authenticated_orchestrator
        orch.setup_all()

        test_id = generate_node_id()

        # Create claim and evidence with edge
        claim_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Claim",
            f"EdgeClaim-{test_id}",
            "Claim for edge preservation test.",
        )
        evidence_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Evidence",
            f"EdgeEvidence-{test_id}",
            "Evidence supporting the claim.",
        )
        add_edge(
            orch.alice_config, orch.alice_token,
            evidence_uri, "dg:supports", claim_uri
        )

        # Export both types
        query = build_edge_bounded_construct(
            source_graph=orch.alice_config.local_graph_uri,
            include_types=[
                "http://example.org/dg/1.0/Evidence",
                "http://example.org/dg/1.0/Claim",
            ],
        )
        exported = sparql_construct(orch.alice_config, orch.alice_token, query)

        g = Graph()
        g.parse(data=exported, format="turtle")

        evidence_ref = URIRef(evidence_uri)
        claim_ref = URIRef(claim_uri)

        # The dg:supports edge should be preserved
        assert (evidence_ref, DG.supports, claim_ref) in g
