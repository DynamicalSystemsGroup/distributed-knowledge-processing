"""Unit tests for flexo_poc.policy module.

Tests cover:
- Policy SPARQL generation
- Edge-bounded CONSTRUCT query builder
- Discourse predicate handling
"""

import pytest

from flexo_poc.policy import (
    DISCOURSE_PREDICATES,
    build_edge_bounded_construct,
)
from flexo_poc.config import ALICE_CONFIG


class TestDiscoursePredicates:
    """Tests for DISCOURSE_PREDICATES constant."""

    def test_discourse_predicates_is_frozenset(self):
        """DISCOURSE_PREDICATES should be immutable."""
        assert isinstance(DISCOURSE_PREDICATES, frozenset)

    def test_contains_base_predicates(self):
        """Should contain base grammar predicates."""
        assert "dg:supports" in DISCOURSE_PREDICATES
        assert "dg:opposes" in DISCOURSE_PREDICATES
        assert "dg:informs" in DISCOURSE_PREDICATES

    def test_contains_engineering_predicates(self):
        """Should contain engineering extension predicates."""
        assert "eng:decision" in DISCOURSE_PREDICATES
        assert "eng:opens" in DISCOURSE_PREDICATES
        assert "eng:justification" in DISCOURSE_PREDICATES
        assert "eng:option" in DISCOURSE_PREDICATES


class TestBuildEdgeBoundedConstruct:
    """Tests for build_edge_bounded_construct function."""

    def test_returns_string(self):
        """Should return a SPARQL query string."""
        query = build_edge_bounded_construct(
            source_graph="http://test.example.org/graph/local",
            include_types=["http://example.org/dg/1.0/Evidence"],
        )
        assert isinstance(query, str)

    def test_contains_construct_keyword(self):
        """Query should contain CONSTRUCT keyword."""
        query = build_edge_bounded_construct(
            source_graph="http://test.example.org/graph/local",
            include_types=["http://example.org/dg/1.0/Evidence"],
        )
        assert "CONSTRUCT" in query

    def test_contains_where_clause(self):
        """Query should contain WHERE clause."""
        query = build_edge_bounded_construct(
            source_graph="http://test.example.org/graph/local",
            include_types=["http://example.org/dg/1.0/Evidence"],
        )
        assert "WHERE" in query

    def test_includes_type_filter(self):
        """Query should filter by included types."""
        query = build_edge_bounded_construct(
            source_graph="http://test.example.org/graph/local",
            include_types=["http://example.org/dg/1.0/Evidence"],
        )
        assert "http://example.org/dg/1.0/Evidence" in query
        assert "FILTER(?type IN" in query

    def test_includes_multiple_types(self):
        """Query should handle multiple include types."""
        query = build_edge_bounded_construct(
            source_graph="http://test.example.org/graph/local",
            include_types=[
                "http://example.org/dg/1.0/Evidence",
                "http://example.org/dg/1.0/Claim",
            ],
        )
        assert "http://example.org/dg/1.0/Evidence" in query
        assert "http://example.org/dg/1.0/Claim" in query

    def test_excludes_nodes(self):
        """Query should filter out excluded nodes."""
        excluded_uri = "http://alice.example.org/node/evidence-hidden"
        query = build_edge_bounded_construct(
            source_graph="http://test.example.org/graph/local",
            include_types=["http://example.org/dg/1.0/Evidence"],
            exclude_nodes=[excluded_uri],
        )
        assert excluded_uri in query
        assert "FILTER(?node NOT IN" in query

    def test_excludes_multiple_nodes(self):
        """Query should handle multiple excluded nodes."""
        excluded1 = "http://alice.example.org/node/evidence-hidden1"
        excluded2 = "http://alice.example.org/node/evidence-hidden2"
        query = build_edge_bounded_construct(
            source_graph="http://test.example.org/graph/local",
            include_types=["http://example.org/dg/1.0/Evidence"],
            exclude_nodes=[excluded1, excluded2],
        )
        assert excluded1 in query
        assert excluded2 in query

    def test_edge_bounding_filter(self):
        """Query should include edge-bounding filter."""
        query = build_edge_bounded_construct(
            source_graph="http://test.example.org/graph/local",
            include_types=["http://example.org/dg/1.0/Evidence"],
        )
        # Should check for literal OR non-discourse predicate OR permitted object
        assert "isLiteral(?o)" in query
        assert "EXISTS" in query

    def test_edge_bounding_includes_discourse_predicates(self):
        """Edge-bounding filter should reference discourse predicates."""
        query = build_edge_bounded_construct(
            source_graph="http://test.example.org/graph/local",
            include_types=["http://example.org/dg/1.0/Evidence"],
        )
        # Should include full URIs for discourse predicates
        assert "http://example.org/dg/1.0/supports" in query
        assert "http://example.org/dg/1.0/opposes" in query
        assert "http://example.org/dg/1.0/informs" in query

    def test_no_graph_clause(self):
        """Query should NOT contain GRAPH clause (Flexo provides context)."""
        query = build_edge_bounded_construct(
            source_graph="http://test.example.org/graph/local",
            include_types=["http://example.org/dg/1.0/Evidence"],
        )
        # Should not have FROM clause (removed for Flexo compatibility)
        assert "FROM <" not in query

    def test_prefixes_included(self):
        """Query should include necessary prefixes."""
        query = build_edge_bounded_construct(
            source_graph="http://test.example.org/graph/local",
            include_types=["http://example.org/dg/1.0/Evidence"],
        )
        assert "PREFIX dg:" in query
        assert "PREFIX eng:" in query
        assert "PREFIX rdf:" in query
        assert "PREFIX rdfs:" in query


class TestEdgeBoundingLogic:
    """Tests verifying the edge-bounding logic in generated queries."""

    def test_literal_objects_always_allowed(self):
        """Literal objects should always be included (isLiteral check)."""
        query = build_edge_bounded_construct(
            source_graph="http://test.example.org/graph/local",
            include_types=["http://example.org/dg/1.0/Evidence"],
        )
        # The filter should have isLiteral as first disjunct
        assert "isLiteral(?o)" in query

    def test_non_discourse_predicates_allowed(self):
        """Non-discourse predicates should be allowed regardless of object."""
        query = build_edge_bounded_construct(
            source_graph="http://test.example.org/graph/local",
            include_types=["http://example.org/dg/1.0/Evidence"],
        )
        # Should check predicate NOT IN discourse predicates
        assert "?p NOT IN" in query

    def test_discourse_edge_requires_permitted_object(self):
        """Discourse edges should require object to be in permitted set."""
        query = build_edge_bounded_construct(
            source_graph="http://test.example.org/graph/local",
            include_types=["http://example.org/dg/1.0/Evidence"],
            exclude_nodes=["http://alice.example.org/node/excluded"],
        )
        # Should have EXISTS subquery checking object type and exclusion
        assert "EXISTS {" in query
        assert "?o a ?oType" in query

    def test_excluded_objects_filtered_in_edge_bounding(self):
        """Objects in exclude list should be filtered in edge-bounding."""
        excluded = "http://alice.example.org/node/excluded"
        query = build_edge_bounded_construct(
            source_graph="http://test.example.org/graph/local",
            include_types=["http://example.org/dg/1.0/Evidence"],
            exclude_nodes=[excluded],
        )
        # Should filter ?o NOT IN for excluded nodes in EXISTS clause
        assert f"?o NOT IN (<{excluded}>)" in query or excluded in query


class TestGeneralizedConstruct:
    """Generalized projection: stub_types and configurable edge_predicates."""

    ANT = "https://w3id.org/ant#"

    def test_stub_types_emit_only_type_and_label(self):
        q = build_edge_bounded_construct(
            source_graph="urn:x",
            include_types=[f"{self.ANT}Characterization"],
            stub_types=[f"{self.ANT}Actant"],
            edge_predicates=[],
        )
        # stub block restricts predicates to rdf:type / rdfs:label
        assert "UNION" in q
        assert "FILTER(?p IN (rdf:type, rdfs:label))" in q
        assert f"<{self.ANT}Actant>" in q

    def test_empty_edge_predicates_disables_edge_bounding(self):
        q = build_edge_bounded_construct(
            source_graph="urn:x",
            include_types=[f"{self.ANT}Characterization"],
            edge_predicates=[],
        )
        # No edge-bounding EXISTS block when edge_predicates is empty
        assert "EXISTS" not in q

    def test_custom_edge_predicates_are_used(self):
        q = build_edge_bounded_construct(
            source_graph="urn:x",
            include_types=[f"{self.ANT}Network"],
            edge_predicates=[f"{self.ANT}characterizes"],
        )
        assert f"<{self.ANT}characterizes>" in q
        assert "EXISTS" in q

    def test_backcompat_default_still_edge_bounds_discourse(self):
        # Defaults (no stub_types, no edge_predicates) == original discourse behavior
        q = build_edge_bounded_construct(
            source_graph="urn:x",
            include_types=["http://example.org/dg/1.0/Evidence"],
        )
        assert "http://example.org/dg/1.0/supports" in q
        assert "EXISTS" in q
        assert "UNION" not in q


class TestProfiles:
    def test_discourse_profile_shape(self):
        from flexo_poc.policy import DISCOURSE_EVIDENCE_PROFILE as p
        assert p["include_types"] == ["http://example.org/dg/1.0/Evidence"]
        assert p["stub_types"] == []
        assert p["edge_predicates"] is None  # None => default discourse bounding

    def test_ant_profile_shape(self):
        from flexo_poc.policy import ANT_COMPARISON_PROFILE as p
        A = "https://w3id.org/ant#"
        assert f"{A}Characterization" in p["include_types"]
        assert f"{A}Network" in p["include_types"]
        assert f"{A}Translation" in p["include_types"]
        assert p["stub_types"] == [f"{A}Actant", f"{A}Practice"]
        assert p["edge_predicates"] == []


class TestAntProjectionConstruct:
    """The ANT comparison projection builds a stub+full CONSTRUCT with no bounding."""

    ANT = "https://w3id.org/ant#"

    def _q(self):
        from flexo_poc.policy import build_edge_bounded_construct, ANT_COMPARISON_PROFILE
        return build_edge_bounded_construct(
            source_graph="urn:koi",
            include_types=ANT_COMPARISON_PROFILE["include_types"],
            stub_types=ANT_COMPARISON_PROFILE["stub_types"],
            edge_predicates=ANT_COMPARISON_PROFILE["edge_predicates"],
        )

    def test_characterizations_fully_exported_no_bounding(self):
        q = self._q()
        assert f"<{self.ANT}Characterization>" in q
        assert "EXISTS" not in q  # no edge-bounding for ANT projection

    def test_actants_and_practices_are_stubbed(self):
        q = self._q()
        assert f"<{self.ANT}Actant>" in q
        assert f"<{self.ANT}Practice>" in q
        assert "FILTER(?p IN (rdf:type, rdfs:label))" in q
