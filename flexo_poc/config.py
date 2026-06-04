"""Instance configuration for Flexo MMS deployments."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


# HTTP client timeout (seconds) for all Flexo API calls. Override via the
# FLEXO_HTTP_TIMEOUT env var. Defaults to 60s, which is fine for a native
# deployment; running the amd64 Flexo images under QEMU emulation (e.g. Colima
# on Apple Silicon) needs a much larger value (e.g. 300) because each layer1
# write runs several SPARQL inspect queries against Fuseki, and a request killed
# mid-write can leave Fuseki spinning on a held transaction.
def _parse_http_timeout(default: int = 60) -> int:
    """Parse FLEXO_HTTP_TIMEOUT, falling back to the default on bad/non-positive
    values rather than raising at import time."""
    raw = os.environ.get("FLEXO_HTTP_TIMEOUT")
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value > 0 else default


HTTP_TIMEOUT = _parse_http_timeout()


@dataclass(frozen=True)
class InstanceConfig:
    """Configuration for a single Flexo MMS instance."""

    name: str
    """Human-readable instance name (e.g., 'alice', 'bob')."""

    layer1_url: str
    """Base URL for the Layer1 API (e.g., 'http://localhost:8080')."""

    auth_url: str
    """Base URL for the Auth service (e.g., 'http://localhost:8082')."""

    username: str
    """Username for authentication."""

    password: str
    """Password for authentication."""

    base_iri: str
    """Base IRI for this instance's namespace (e.g., 'http://alice.example.org/')."""

    token: Optional[str] = None
    """Static bearer token. If set, it is used directly and the auth_url/login
    flow is skipped. Use for hosted Layer1 services (e.g. try-layer1) that accept
    a pre-issued JWT instead of an LDAP /login. Local instances leave this None."""

    @property
    def agent_uri(self) -> str:
        """URI for this instance's agent."""
        return f"{self.base_iri}agent"

    @property
    def local_graph_uri(self) -> str:
        """URI for this instance's local discourse graph."""
        return f"{self.base_iri}graph/local"

    def node_uri(self, node_type: str, node_id: str) -> str:
        """Generate a node URI for this instance."""
        return f"{self.base_iri}node/{node_type.lower()}-{node_id}"

    def policy_uri(self, policy_name: str) -> str:
        """Generate a policy URI for this instance."""
        return f"{self.base_iri}policy/{policy_name}"

    def ingested_graph_uri(self, source_name: str) -> str:
        """Generate URI for an ingested graph from a source."""
        return f"{self.base_iri}graph/ingested-{source_name}"


# Default configurations for the two-instance POC setup
ALICE_CONFIG = InstanceConfig(
    name="alice",
    layer1_url="http://localhost:8080",
    auth_url="http://localhost:8082",
    username="user01",
    password="password1",
    base_iri="http://alice.example.org/",
)

BOB_CONFIG = InstanceConfig(
    name="bob",
    layer1_url="http://localhost:8180",
    auth_url="http://localhost:8182",
    username="user01",
    password="password1",
    base_iri="http://bob.example.org/",
)


# Flexo organization structure constants.
# ORG_NAME is overridable via FLEXO_ORG_NAME so a shared/multi-tenant Layer1
# (e.g. the hosted try-layer1 service) can use a run-unique org and avoid
# colliding with existing data.
ORG_NAME = os.environ.get("FLEXO_ORG_NAME", "discourse")
REPO_NAME = "knowledge"
MAIN_BRANCH = "master"  # Flexo creates "master" by default
POLICIES_BRANCH = "policies"
ONTOLOGY_BRANCH = "ontology"


def ingested_branch_name(source_name: str) -> str:
    """Generate branch name for ingested data from a source."""
    return f"ingested-{source_name}"


# Paths to ontology and shapes files
PACKAGE_DIR = Path(__file__).parent
ONTOLOGY_DIR = PACKAGE_DIR / "ontology"
SHAPES_DIR = PACKAGE_DIR / "shapes"

DG_ONTOLOGY_PATH = ONTOLOGY_DIR / "dg.ttl"
ENG_ONTOLOGY_PATH = ONTOLOGY_DIR / "eng.ttl"
SHAPES_PATH = SHAPES_DIR / "shapes.ttl"
