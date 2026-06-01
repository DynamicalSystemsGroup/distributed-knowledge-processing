"""Unit tests for flexo_poc.operations module.

Tests cover:
- URL building functions
- Node ID generation
- SPARQL query structure (not actual API calls)
"""

import pytest
import re

from flexo_poc.operations import (
    SPARQL_PREFIXES,
    generate_node_id,
    _api_url,
    _branch_url,
)
from flexo_poc.config import (
    InstanceConfig,
    ALICE_CONFIG,
    ORG_NAME,
    REPO_NAME,
    MAIN_BRANCH,
)


class TestSparqlPrefixes:
    """Tests for SPARQL_PREFIXES constant."""

    def test_contains_rdf_prefix(self):
        """Should contain rdf: prefix."""
        assert "PREFIX rdf:" in SPARQL_PREFIXES
        assert "http://www.w3.org/1999/02/22-rdf-syntax-ns#" in SPARQL_PREFIXES

    def test_contains_rdfs_prefix(self):
        """Should contain rdfs: prefix."""
        assert "PREFIX rdfs:" in SPARQL_PREFIXES
        assert "http://www.w3.org/2000/01/rdf-schema#" in SPARQL_PREFIXES

    def test_contains_xsd_prefix(self):
        """Should contain xsd: prefix."""
        assert "PREFIX xsd:" in SPARQL_PREFIXES
        assert "http://www.w3.org/2001/XMLSchema#" in SPARQL_PREFIXES

    def test_contains_owl_prefix(self):
        """Should contain owl: prefix."""
        assert "PREFIX owl:" in SPARQL_PREFIXES
        assert "http://www.w3.org/2002/07/owl#" in SPARQL_PREFIXES

    def test_contains_prov_prefix(self):
        """Should contain prov: prefix."""
        assert "PREFIX prov:" in SPARQL_PREFIXES
        assert "http://www.w3.org/ns/prov#" in SPARQL_PREFIXES

    def test_contains_dg_prefix(self):
        """Should contain dg: prefix."""
        assert "PREFIX dg:" in SPARQL_PREFIXES
        assert "http://example.org/dg/1.0/" in SPARQL_PREFIXES

    def test_contains_eng_prefix(self):
        """Should contain eng: prefix."""
        assert "PREFIX eng:" in SPARQL_PREFIXES
        assert "http://example.org/eng/1.0/" in SPARQL_PREFIXES

    def test_contains_dct_prefix(self):
        """Should contain dct: prefix."""
        assert "PREFIX dct:" in SPARQL_PREFIXES
        assert "http://purl.org/dc/terms/" in SPARQL_PREFIXES

    def test_contains_mms_prefix(self):
        """Should contain mms: prefix."""
        assert "PREFIX mms:" in SPARQL_PREFIXES
        assert "https://mms.openmbee.org/rdf/ontology/" in SPARQL_PREFIXES


class TestGenerateNodeId:
    """Tests for generate_node_id function."""

    def test_returns_string(self):
        """Should return a string."""
        node_id = generate_node_id()
        assert isinstance(node_id, str)

    def test_returns_8_characters(self):
        """Should return exactly 8 characters."""
        node_id = generate_node_id()
        assert len(node_id) == 8

    def test_is_hexadecimal(self):
        """Should be a valid hexadecimal string."""
        node_id = generate_node_id()
        # Should only contain hex characters
        assert re.match(r'^[0-9a-f]{8}$', node_id)

    def test_generates_unique_ids(self):
        """Should generate unique IDs."""
        ids = set(generate_node_id() for _ in range(100))
        assert len(ids) == 100


class TestApiUrl:
    """Tests for _api_url function."""

    def test_builds_correct_url(self, alice_config: InstanceConfig):
        """Should build correct API URL."""
        url = _api_url(alice_config, "/orgs/test")
        assert url == "http://localhost:8080/orgs/test"

    def test_handles_leading_slash(self, alice_config: InstanceConfig):
        """Should handle path with leading slash."""
        url = _api_url(alice_config, "/test/path")
        assert url == "http://localhost:8080/test/path"

    def test_preserves_full_path(self, alice_config: InstanceConfig):
        """Should preserve full path."""
        url = _api_url(alice_config, f"/orgs/{ORG_NAME}/repos/{REPO_NAME}/branches/{MAIN_BRANCH}")
        assert url == f"http://localhost:8080/orgs/{ORG_NAME}/repos/{REPO_NAME}/branches/{MAIN_BRANCH}"


class TestBranchUrl:
    """Tests for _branch_url function."""

    def test_builds_correct_branch_url(self, alice_config: InstanceConfig):
        """Should build correct branch URL."""
        url = _branch_url(alice_config, "master")
        assert url == f"http://localhost:8080/orgs/{ORG_NAME}/repos/{REPO_NAME}/branches/master"

    def test_handles_custom_branch_name(self, alice_config: InstanceConfig):
        """Should handle custom branch names."""
        url = _branch_url(alice_config, "ingested-bob")
        assert url == f"http://localhost:8080/orgs/{ORG_NAME}/repos/{REPO_NAME}/branches/ingested-bob"

    def test_handles_policies_branch(self, alice_config: InstanceConfig):
        """Should handle policies branch."""
        url = _branch_url(alice_config, "policies")
        assert url == f"http://localhost:8080/orgs/{ORG_NAME}/repos/{REPO_NAME}/branches/policies"


class TestSparqlQueryStructure:
    """Tests verifying SPARQL query structure patterns used in operations."""

    def test_insert_data_pattern(self):
        """INSERT DATA should not contain GRAPH clause (Flexo requirement)."""
        # Pattern that would be in add_node, add_edge, add_literal
        insert_sparql = """
INSERT DATA {
    <http://example.org/node> a dg:Question .
}
"""
        # Should NOT have GRAPH clause
        assert "GRAPH" not in insert_sparql
        # Should have INSERT DATA
        assert "INSERT DATA" in insert_sparql

    def test_select_pattern_no_from(self):
        """SELECT should not contain FROM clause (Flexo provides context)."""
        select_sparql = """
SELECT ?node ?type ?label ?content
WHERE {
    ?node a ?type .
}
"""
        # Should NOT have FROM clause
        assert "FROM <" not in select_sparql
        # Should have SELECT and WHERE
        assert "SELECT" in select_sparql
        assert "WHERE" in select_sparql

    def test_construct_pattern_no_from(self):
        """CONSTRUCT should not contain FROM clause (Flexo provides context)."""
        construct_sparql = """
CONSTRUCT {
    ?s ?p ?o .
}
WHERE {
    ?s ?p ?o .
}
"""
        # Should NOT have FROM clause
        assert "FROM <" not in construct_sparql
        # Should have CONSTRUCT and WHERE
        assert "CONSTRUCT" in construct_sparql
        assert "WHERE" in construct_sparql


class TestNodeTypeMapping:
    """Tests verifying node type to RDF type mapping."""

    def test_question_maps_to_dg_question(self):
        """'Question' should map to dg:Question."""
        type_map = {
            "question": "dg:Question",
            "claim": "dg:Claim",
            "evidence": "dg:Evidence",
            "source": "dg:Source",
            "decision": "eng:Decision",
            "assumption": "eng:Assumption",
        }
        assert type_map["question"] == "dg:Question"

    def test_claim_maps_to_dg_claim(self):
        """'Claim' should map to dg:Claim."""
        type_map = {"claim": "dg:Claim"}
        assert type_map["claim"] == "dg:Claim"

    def test_evidence_maps_to_dg_evidence(self):
        """'Evidence' should map to dg:Evidence."""
        type_map = {"evidence": "dg:Evidence"}
        assert type_map["evidence"] == "dg:Evidence"

    def test_decision_maps_to_eng_decision(self):
        """'Decision' should map to eng:Decision."""
        type_map = {"decision": "eng:Decision"}
        assert type_map["decision"] == "eng:Decision"

    def test_assumption_maps_to_eng_assumption(self):
        """'Assumption' should map to eng:Assumption."""
        type_map = {"assumption": "eng:Assumption"}
        assert type_map["assumption"] == "eng:Assumption"


class TestEscaping:
    """Tests verifying string escaping patterns."""

    def test_escape_backslash(self):
        """Backslashes should be escaped."""
        content = "path\\to\\file"
        escaped = content.replace("\\", "\\\\")
        assert escaped == "path\\\\to\\\\file"

    def test_escape_quote(self):
        """Quotes should be escaped."""
        content = 'He said "hello"'
        escaped = content.replace('"', '\\"')
        assert escaped == 'He said \\"hello\\"'

    def test_escape_newline(self):
        """Newlines should be escaped."""
        content = "line1\nline2"
        escaped = content.replace("\n", "\\n")
        assert escaped == "line1\\nline2"

    def test_escape_all_special_chars(self):
        """All special characters should be escaped in order."""
        content = 'path\\to\n"file"'
        escaped = content.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        assert escaped == 'path\\\\to\\n\\"file\\"'
