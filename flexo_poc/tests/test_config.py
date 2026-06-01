"""Unit tests for flexo_poc.config module."""

import pytest
from pathlib import Path

from flexo_poc.config import (
    InstanceConfig,
    ALICE_CONFIG,
    BOB_CONFIG,
    ORG_NAME,
    REPO_NAME,
    MAIN_BRANCH,
    POLICIES_BRANCH,
    ONTOLOGY_BRANCH,
    ingested_branch_name,
    PACKAGE_DIR,
    ONTOLOGY_DIR,
    SHAPES_DIR,
    DG_ONTOLOGY_PATH,
    ENG_ONTOLOGY_PATH,
    SHAPES_PATH,
)


class TestInstanceConfig:
    """Tests for InstanceConfig dataclass."""

    def test_alice_config_exists(self):
        """ALICE_CONFIG should be defined with correct values."""
        assert ALICE_CONFIG.name == "alice"
        assert ALICE_CONFIG.layer1_url == "http://localhost:8080"
        assert ALICE_CONFIG.auth_url == "http://localhost:8082"
        assert ALICE_CONFIG.username == "user01"
        assert ALICE_CONFIG.base_iri == "http://alice.example.org/"

    def test_bob_config_exists(self):
        """BOB_CONFIG should be defined with correct values."""
        assert BOB_CONFIG.name == "bob"
        assert BOB_CONFIG.layer1_url == "http://localhost:8180"
        assert BOB_CONFIG.auth_url == "http://localhost:8182"
        assert BOB_CONFIG.username == "user01"
        assert BOB_CONFIG.base_iri == "http://bob.example.org/"

    def test_agent_uri(self, alice_config: InstanceConfig):
        """agent_uri should return correct URI."""
        assert alice_config.agent_uri == "http://alice.example.org/agent"

    def test_local_graph_uri(self, alice_config: InstanceConfig):
        """local_graph_uri should return correct URI."""
        assert alice_config.local_graph_uri == "http://alice.example.org/graph/local"

    def test_node_uri_question(self, alice_config: InstanceConfig):
        """node_uri should generate correct question URI."""
        uri = alice_config.node_uri("Question", "abc12345")
        assert uri == "http://alice.example.org/node/question-abc12345"

    def test_node_uri_evidence(self, alice_config: InstanceConfig):
        """node_uri should generate correct evidence URI."""
        uri = alice_config.node_uri("Evidence", "xyz98765")
        assert uri == "http://alice.example.org/node/evidence-xyz98765"

    def test_node_uri_lowercase(self, alice_config: InstanceConfig):
        """node_uri should convert type to lowercase."""
        uri = alice_config.node_uri("DECISION", "test1234")
        assert uri == "http://alice.example.org/node/decision-test1234"

    def test_policy_uri(self, alice_config: InstanceConfig):
        """policy_uri should generate correct policy URI."""
        uri = alice_config.policy_uri("evidence-sharing")
        assert uri == "http://alice.example.org/policy/evidence-sharing"

    def test_ingested_graph_uri(self, alice_config: InstanceConfig):
        """ingested_graph_uri should generate correct URI."""
        uri = alice_config.ingested_graph_uri("bob")
        assert uri == "http://alice.example.org/graph/ingested-bob"

    def test_config_is_frozen(self):
        """InstanceConfig should be immutable (frozen)."""
        with pytest.raises(AttributeError):
            ALICE_CONFIG.name = "modified"


class TestConstants:
    """Tests for module-level constants."""

    def test_org_name(self):
        """ORG_NAME should be 'discourse'."""
        assert ORG_NAME == "discourse"

    def test_repo_name(self):
        """REPO_NAME should be 'knowledge'."""
        assert REPO_NAME == "knowledge"

    def test_main_branch(self):
        """MAIN_BRANCH should be 'master' (Flexo default)."""
        assert MAIN_BRANCH == "master"

    def test_policies_branch(self):
        """POLICIES_BRANCH should be 'policies'."""
        assert POLICIES_BRANCH == "policies"

    def test_ontology_branch(self):
        """ONTOLOGY_BRANCH should be 'ontology'."""
        assert ONTOLOGY_BRANCH == "ontology"

    def test_ingested_branch_name(self):
        """ingested_branch_name should generate correct branch name."""
        assert ingested_branch_name("alice") == "ingested-alice"
        assert ingested_branch_name("bob") == "ingested-bob"


class TestPaths:
    """Tests for file path constants."""

    def test_package_dir_exists(self):
        """PACKAGE_DIR should exist."""
        assert PACKAGE_DIR.exists()
        assert PACKAGE_DIR.is_dir()

    def test_ontology_dir_exists(self):
        """ONTOLOGY_DIR should exist."""
        assert ONTOLOGY_DIR.exists()
        assert ONTOLOGY_DIR.is_dir()

    def test_shapes_dir_exists(self):
        """SHAPES_DIR should exist."""
        assert SHAPES_DIR.exists()
        assert SHAPES_DIR.is_dir()

    def test_dg_ontology_path_exists(self):
        """DG_ONTOLOGY_PATH should point to existing file."""
        assert DG_ONTOLOGY_PATH.exists()
        assert DG_ONTOLOGY_PATH.suffix == ".ttl"

    def test_eng_ontology_path_exists(self):
        """ENG_ONTOLOGY_PATH should point to existing file."""
        assert ENG_ONTOLOGY_PATH.exists()
        assert ENG_ONTOLOGY_PATH.suffix == ".ttl"

    def test_shapes_path_exists(self):
        """SHAPES_PATH should point to existing file."""
        assert SHAPES_PATH.exists()
        assert SHAPES_PATH.suffix == ".ttl"
