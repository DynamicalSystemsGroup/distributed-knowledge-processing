"""Flexo POC: Polycentric Discourse Graph on Flexo MMS.

This package implements a thin orchestration layer for running discourse graphs
on two independent Flexo MMS instances (Alice on instance-a, Bob on instance-b).
"""

from flexo_poc.config import InstanceConfig, ALICE_CONFIG, BOB_CONFIG
from flexo_poc.orchestrator import PolycentricOrchestrator

__all__ = [
    "InstanceConfig",
    "ALICE_CONFIG",
    "BOB_CONFIG",
    "PolycentricOrchestrator",
]
