"""Pytest configuration and fixtures for flexo_poc tests.

This module provides:
- Fixtures for unit tests (no Flexo required)
- Fixtures for integration tests (Flexo required)
- Gating mechanism to skip integration tests when Flexo is unavailable
"""

import pytest
import requests
from typing import Generator

from flexo_poc.config import (
    InstanceConfig,
    ALICE_CONFIG,
    BOB_CONFIG,
)
from flexo_poc.auth import get_token, AuthError
from flexo_poc.orchestrator import PolycentricOrchestrator


# -----------------------------------------------------------------------------
# Flexo availability detection
# -----------------------------------------------------------------------------

def is_flexo_available(config: InstanceConfig, timeout: float = 2.0) -> bool:
    """Check if a Flexo instance is available."""
    try:
        response = requests.get(
            f"{config.auth_url}/login",
            auth=(config.username, config.password),
            timeout=timeout,
        )
        return response.status_code == 200
    except requests.RequestException:
        return False


def is_alice_available() -> bool:
    """Check if Alice's Flexo instance is available."""
    return is_flexo_available(ALICE_CONFIG)


def is_bob_available() -> bool:
    """Check if Bob's Flexo instance is available."""
    return is_flexo_available(BOB_CONFIG)


def are_both_instances_available() -> bool:
    """Check if both Flexo instances are available."""
    return is_alice_available() and is_bob_available()


# -----------------------------------------------------------------------------
# Skip markers for integration tests
# -----------------------------------------------------------------------------

# Marker to skip if Flexo is not available
requires_flexo = pytest.mark.skipif(
    not are_both_instances_available(),
    reason="Flexo instances not available (start with docker-compose)"
)

requires_alice = pytest.mark.skipif(
    not is_alice_available(),
    reason="Alice's Flexo instance not available"
)

requires_bob = pytest.mark.skipif(
    not is_bob_available(),
    reason="Bob's Flexo instance not available"
)


# -----------------------------------------------------------------------------
# Unit test fixtures (no Flexo required)
# -----------------------------------------------------------------------------

@pytest.fixture
def alice_config() -> InstanceConfig:
    """Fixture providing Alice's instance configuration."""
    return ALICE_CONFIG


@pytest.fixture
def bob_config() -> InstanceConfig:
    """Fixture providing Bob's instance configuration."""
    return BOB_CONFIG


@pytest.fixture
def sample_node_uris(alice_config: InstanceConfig) -> dict[str, str]:
    """Fixture providing sample node URIs for testing."""
    return {
        "q1": alice_config.node_uri("question", "q1-test123"),
        "c1": alice_config.node_uri("claim", "c1-test456"),
        "e1": alice_config.node_uri("evidence", "e1-test789"),
        "e2": alice_config.node_uri("evidence", "e2-hidden01"),
        "d1": alice_config.node_uri("decision", "d1-test012"),
    }


@pytest.fixture
def sample_turtle() -> str:
    """Fixture providing sample Turtle RDF data."""
    return '''
@prefix dg: <http://example.org/dg/1.0/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

<http://alice.example.org/node/evidence-e1> a dg:Evidence ;
    rdfs:label "DeltaV" ;
    dg:content "Delta-V budget: 3.2 km/s required." ;
    dg:created "2026-06-01T12:00:00Z"^^xsd:dateTime .

<http://alice.example.org/node/evidence-e2> a dg:Evidence ;
    rdfs:label "Schedule" ;
    dg:content "Development schedule: 18 months." ;
    dg:created "2026-06-01T12:00:00Z"^^xsd:dateTime .
'''


# -----------------------------------------------------------------------------
# Integration test fixtures (Flexo required)
# -----------------------------------------------------------------------------

@pytest.fixture
def alice_token(alice_config: InstanceConfig) -> str:
    """Fixture providing an authenticated token for Alice's instance.

    Skips if Flexo is not available.
    """
    if not is_alice_available():
        pytest.skip("Alice's Flexo instance not available")
    return get_token(alice_config)


@pytest.fixture
def bob_token(bob_config: InstanceConfig) -> str:
    """Fixture providing an authenticated token for Bob's instance.

    Skips if Flexo is not available.
    """
    if not is_bob_available():
        pytest.skip("Bob's Flexo instance not available")
    return get_token(bob_config)


@pytest.fixture
def orchestrator() -> PolycentricOrchestrator:
    """Fixture providing an unauthenticated orchestrator."""
    return PolycentricOrchestrator()


@pytest.fixture
def authenticated_orchestrator() -> PolycentricOrchestrator:
    """Fixture providing an authenticated orchestrator.

    Skips if Flexo instances are not available.
    """
    if not are_both_instances_available():
        pytest.skip("Flexo instances not available")

    orch = PolycentricOrchestrator()
    orch.authenticate_all()
    return orch


@pytest.fixture
def setup_orchestrator(authenticated_orchestrator: PolycentricOrchestrator) -> PolycentricOrchestrator:
    """Fixture providing an orchestrator with instances set up.

    This sets up the org/repo/branch structure on both instances.
    """
    authenticated_orchestrator.setup_all()
    return authenticated_orchestrator
