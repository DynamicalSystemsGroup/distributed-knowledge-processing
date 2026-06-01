"""Integration tests for flexo_poc module.

These tests require Flexo instances to be running.
They are automatically skipped if Flexo is not available.

Tests cover:
- Authentication flow
- Org/repo/branch creation
- Node and edge operations
- Graph queries and CONSTRUCT
- Cross-instance operations
"""

import pytest
from rdflib import Graph, Namespace

from flexo_poc.config import (
    InstanceConfig,
    ALICE_CONFIG,
    BOB_CONFIG,
    ORG_NAME,
    REPO_NAME,
    MAIN_BRANCH,
)
from flexo_poc.auth import get_token, AuthError
from flexo_poc.operations import (
    create_org,
    create_repo,
    create_branch,
    setup_instance,
    add_node,
    add_edge,
    query_nodes,
    get_graph,
    put_graph,
    sparql_construct,
    generate_node_id,
    FlexoError,
)
from flexo_poc.orchestrator import PolycentricOrchestrator

from flexo_poc.tests.conftest import requires_flexo, requires_alice, requires_bob


# Namespaces
DG = Namespace("http://example.org/dg/1.0/")
ENG = Namespace("http://example.org/eng/1.0/")
RDF = Namespace("http://www.w3.org/1999/02/22-rdf-syntax-ns#")


@requires_alice
class TestAuthIntegration:
    """Integration tests for authentication."""

    def test_get_token_returns_string(self, alice_config: InstanceConfig):
        """get_token should return a JWT token string."""
        token = get_token(alice_config)
        assert isinstance(token, str)
        assert len(token) > 0

    def test_token_is_jwt_format(self, alice_config: InstanceConfig):
        """Token should be in JWT format (three dot-separated parts)."""
        token = get_token(alice_config)
        parts = token.split(".")
        assert len(parts) == 3

    def test_bob_token_also_works(self, bob_config: InstanceConfig):
        """Bob's instance should also return a valid token."""
        if not requires_bob:
            pytest.skip("Bob's Flexo instance not available")
        token = get_token(bob_config)
        assert isinstance(token, str)
        assert len(token.split(".")) == 3


@requires_alice
class TestSetupIntegration:
    """Integration tests for instance setup."""

    def test_create_org(self, alice_config: InstanceConfig, alice_token: str):
        """Should create org without error."""
        create_org(alice_config, alice_token)

    def test_create_repo(self, alice_config: InstanceConfig, alice_token: str):
        """Should create repo without error."""
        create_org(alice_config, alice_token)
        create_repo(alice_config, alice_token)

    def test_create_branch(self, alice_config: InstanceConfig, alice_token: str):
        """Should create branch without error."""
        create_org(alice_config, alice_token)
        create_repo(alice_config, alice_token)
        branch_name = f"test-branch-{generate_node_id()}"
        create_branch(alice_config, alice_token, branch_name)

    def test_setup_instance(self, alice_config: InstanceConfig, alice_token: str):
        """setup_instance should complete without error."""
        setup_instance(alice_config, alice_token)


@requires_alice
class TestNodeOperationsIntegration:
    """Integration tests for node operations."""

    def test_add_question_node(self, alice_config: InstanceConfig, alice_token: str):
        """Should add a Question node."""
        setup_instance(alice_config, alice_token)
        node_uri = add_node(
            alice_config,
            alice_token,
            "Question",
            "TestQ",
            "What is being tested?",
        )
        assert alice_config.base_iri in node_uri
        assert "question" in node_uri

    def test_add_claim_node(self, alice_config: InstanceConfig, alice_token: str):
        """Should add a Claim node."""
        setup_instance(alice_config, alice_token)
        node_uri = add_node(
            alice_config,
            alice_token,
            "Claim",
            "TestClaim",
            "This is a test claim.",
        )
        assert "claim" in node_uri

    def test_add_evidence_node(self, alice_config: InstanceConfig, alice_token: str):
        """Should add an Evidence node."""
        setup_instance(alice_config, alice_token)
        node_uri = add_node(
            alice_config,
            alice_token,
            "Evidence",
            "TestEvidence",
            "Supporting evidence data.",
        )
        assert "evidence" in node_uri

    def test_add_decision_node(self, alice_config: InstanceConfig, alice_token: str):
        """Should add a Decision node (eng: namespace)."""
        setup_instance(alice_config, alice_token)
        node_uri = add_node(
            alice_config,
            alice_token,
            "Decision",
            "TestDecision",
            "Decision content.",
        )
        assert "decision" in node_uri

    def test_add_node_with_custom_id(self, alice_config: InstanceConfig, alice_token: str):
        """Should use custom node ID when provided."""
        setup_instance(alice_config, alice_token)
        custom_id = "custom123"
        node_uri = add_node(
            alice_config,
            alice_token,
            "Question",
            "CustomQ",
            "Question with custom ID",
            node_id=custom_id,
        )
        assert custom_id in node_uri

    def test_add_edge_between_nodes(self, alice_config: InstanceConfig, alice_token: str):
        """Should add an edge between two nodes."""
        setup_instance(alice_config, alice_token)

        claim_uri = add_node(
            alice_config, alice_token,
            "Claim", "EdgeTestClaim", "Claim for edge test."
        )
        evidence_uri = add_node(
            alice_config, alice_token,
            "Evidence", "EdgeTestEvidence", "Evidence for edge test."
        )

        # Should not raise
        add_edge(
            alice_config, alice_token,
            evidence_uri, "dg:supports", claim_uri
        )


@requires_alice
class TestQueryIntegration:
    """Integration tests for query operations."""

    def test_query_nodes_returns_list(self, alice_config: InstanceConfig, alice_token: str):
        """query_nodes should return a list."""
        setup_instance(alice_config, alice_token)
        results = query_nodes(alice_config, alice_token)
        assert isinstance(results, list)

    def test_query_nodes_by_type(self, alice_config: InstanceConfig, alice_token: str):
        """Should filter nodes by type."""
        setup_instance(alice_config, alice_token)

        # Add a question
        add_node(
            alice_config, alice_token,
            "Question", "TypeTestQ", "Question for type filter test."
        )

        results = query_nodes(alice_config, alice_token, "dg:Question")
        # Should have at least one question
        assert any("Question" in str(r.get("type", {}).get("value", "")) for r in results)

    def test_get_graph_returns_turtle(self, alice_config: InstanceConfig, alice_token: str):
        """get_graph should return Turtle content."""
        setup_instance(alice_config, alice_token)

        add_node(
            alice_config, alice_token,
            "Question", "GraphTestQ", "Question for graph test."
        )

        turtle = get_graph(alice_config, alice_token)
        assert isinstance(turtle, str)
        # Should be parseable as Turtle
        g = Graph()
        g.parse(data=turtle, format="turtle")
        assert len(g) > 0

    def test_sparql_construct_returns_turtle(self, alice_config: InstanceConfig, alice_token: str):
        """sparql_construct should return Turtle."""
        setup_instance(alice_config, alice_token)

        add_node(
            alice_config, alice_token,
            "Question", "ConstructTestQ", "Question for CONSTRUCT test."
        )

        query = """
PREFIX dg: <http://example.org/dg/1.0/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

CONSTRUCT {
    ?s ?p ?o .
}
WHERE {
    ?s a dg:Question .
    ?s ?p ?o .
}
"""
        turtle = sparql_construct(alice_config, alice_token, query)
        assert isinstance(turtle, str)


@requires_alice
class TestPutGraphIntegration:
    """Integration tests for put_graph operation."""

    def test_put_graph_replaces_content(self, alice_config: InstanceConfig, alice_token: str):
        """put_graph should replace graph content."""
        setup_instance(alice_config, alice_token)

        # Create a test branch
        branch_name = f"put-test-{generate_node_id()}"
        create_branch(alice_config, alice_token, branch_name)

        # Put new content
        test_turtle = """
@prefix dg: <http://example.org/dg/1.0/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

<http://test.example.org/node/q1> a dg:Question ;
    rdfs:label "PutTest" ;
    dg:content "Question from put_graph test." .
"""
        put_graph(alice_config, alice_token, test_turtle, branch=branch_name)

        # Verify content
        retrieved = get_graph(alice_config, alice_token, branch=branch_name)
        assert "PutTest" in retrieved


@requires_flexo
class TestOrchestratorIntegration:
    """Integration tests for PolycentricOrchestrator."""

    def test_orchestrator_authenticate_all(self):
        """authenticate_all should get tokens for both instances."""
        orch = PolycentricOrchestrator()
        orch.authenticate_all()

        assert orch.alice_token is not None
        assert orch.bob_token is not None

    def test_orchestrator_setup_all(self):
        """setup_all should initialize both instances."""
        orch = PolycentricOrchestrator()
        orch.authenticate_all()
        orch.setup_all()
        # Should complete without error

    def test_orchestrator_has_correct_configs(self):
        """Orchestrator should have correct configs."""
        orch = PolycentricOrchestrator()
        assert orch.alice_config == ALICE_CONFIG
        assert orch.bob_config == BOB_CONFIG


@requires_flexo
class TestCrossInstanceOperations:
    """Integration tests for cross-instance operations."""

    def test_alice_and_bob_isolated(self, authenticated_orchestrator: PolycentricOrchestrator):
        """Data added to Alice should not appear in Bob."""
        orch = authenticated_orchestrator
        orch.setup_all()

        # Add a unique node to Alice
        unique_id = generate_node_id()
        node_uri = add_node(
            orch.alice_config,
            orch.alice_token,
            "Question",
            f"IsolationTest-{unique_id}",
            "This should only be in Alice.",
        )

        # Query Alice - should find it
        alice_results = query_nodes(orch.alice_config, orch.alice_token, "dg:Question")
        alice_uris = [r.get("node", {}).get("value", "") for r in alice_results]
        assert node_uri in alice_uris

        # Query Bob - should NOT find it
        bob_results = query_nodes(orch.bob_config, orch.bob_token, "dg:Question")
        bob_uris = [r.get("node", {}).get("value", "") for r in bob_results]
        assert node_uri not in bob_uris
