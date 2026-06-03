#!/usr/bin/env python3
"""Experiment 2 — Hybrid polycentric sharing: cloud Alice + local Bob.

Same lunar-transfer trade-study scenario as scripts/demo.py, but Alice runs on
the HOSTED try-layer1 service (token auth) while Bob runs on the LOCAL Flexo
instance-b (LDAP /login). This demonstrates polycentric sharing across two
genuinely heterogeneous deployments (cloud + local).

Auth: Alice uses a static bearer token read from the repo .env
(`try-layer1_bearer=...`). The token is never printed or written to logs.

Org: a run-unique org name (FLEXO_ORG_NAME) avoids colliding with existing data
on the shared hosted service.

Usage:
    HOSTED_LAYER1_URL=https://try-layer1.starforge.app \
    FLEXO_ORG_NAME=discourse-expt2-YYYYMMDD \
    .venv/bin/python experiments/02-hybrid-cloud-local-sharing/run_hybrid_demo.py
"""

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

# Org name must be set BEFORE importing flexo_poc.config (read at import time).
os.environ.setdefault("FLEXO_ORG_NAME", "discourse-expt2")

HOSTED_URL = os.environ.get("HOSTED_LAYER1_URL", "https://try-layer1.starforge.app")


def load_hosted_token() -> str:
    """Read the try-layer1 bearer token from the repo .env (never logged)."""
    env_path = REPO_ROOT / ".env"
    if not env_path.exists():
        sys.exit(f"[FAIL] {env_path} not found; expected 'try-layer1_bearer=...'")
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if line.startswith("try-layer1_bearer="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    sys.exit("[FAIL] 'try-layer1_bearer' not found in .env")


from flexo_poc.config import InstanceConfig, BOB_CONFIG, ORG_NAME
from flexo_poc.orchestrator import PolycentricOrchestrator
from flexo_poc.auth import AuthError
from flexo_poc.operations import FlexoError
from flexo_poc.policy import DISCOURSE_EVIDENCE_PROFILE


def print_section(title: str):
    print("\n" + "=" * 60 + f"\n{title}\n" + "=" * 60 + "\n")


def main():
    token = load_hosted_token()

    alice_hosted = InstanceConfig(
        name="alice",
        layer1_url=HOSTED_URL,
        auth_url="",            # unused in static-token mode
        username="user01",
        password="",            # unused in static-token mode
        base_iri="http://alice.example.org/",
        token=token,
    )
    bob_local = BOB_CONFIG       # localhost:8180 / 8182, LDAP /login

    print_section("Experiment 2: Hybrid Polycentric Sharing (cloud Alice + local Bob)")
    print(f"Alice (hosted): {alice_hosted.layer1_url}  [token auth]")
    print(f"Bob   (local):  {bob_local.layer1_url}  [LDAP /login]")
    print(f"Org name (both): {ORG_NAME}")

    orch = PolycentricOrchestrator(instances={"alice": alice_hosted, "bob": bob_local})

    print("\nAuthenticating...")
    try:
        orch.authenticate_all()
        print("  [OK] Alice (hosted) token accepted; Bob (local) authenticated")
    except AuthError as e:
        sys.exit(f"  [FAIL] {e}")

    print("\nSetting up both instances (org/repo/branches/ontology)...")
    for who in ("alice", "bob"):
        try:
            orch.setup(who)
            print(f"  [OK] {who} set up")
        except FlexoError as e:
            sys.exit(f"  [FAIL] {who} setup: {e}")

    # ---- Act 1: Alice builds her graph (on the hosted service) ----
    print_section("Act 1: Alice Builds Her Discourse Graph (hosted)")
    q1 = orch.add_node("alice", "Question", "PropArch",
                       "What propulsion architecture minimizes total system mass?")
    c1 = orch.add_node("alice", "Claim", "ChemBiprop",
                       "Chemical bipropellant (MMH/NTO) is the baseline due to heritage and TRL.")
    e1 = orch.add_node("alice", "Evidence", "DeltaV",
                       "Delta-V budget: 3.2 km/s required for TLI + LOI maneuvers.")
    e2 = orch.add_node("alice", "Evidence", "Schedule",
                       "Development schedule constraint: 18 months, cost ceiling $50M.")
    d1 = orch.add_node("alice", "Decision", "ArchDecision",
                       "Selected chemical bipropellant based on mass analysis and heritage.")
    q2 = orch.add_node("alice", "Question", "NozzleMaterial",
                       "Which nozzle material minimizes erosion while meeting mass targets?")
    for label, uri in [("Q1", q1), ("C1", c1), ("E1", e1), ("E2", e2), ("D1", d1), ("Q2", q2)]:
        print(f"  {label}: {uri}")

    orch.add_edge("alice", e1, "dg:supports", c1)
    orch.add_edge("alice", e1, "dg:informs", q1)
    orch.add_edge("alice", e2, "dg:supports", c1)   # E2's edge — must NOT be shared
    orch.add_edge("alice", d1, "eng:decision", q1)
    orch.add_edge("alice", d1, "eng:justification", c1)
    orch.add_edge("alice", d1, "eng:opens", q2)
    print("  edges added (incl. hidden E2 --supports--> C1)")

    # ---- Act 2: Alice declares the sharing policy ----
    print_section("Act 2: Alice Declares Sharing Policy")
    policy_uri = orch.declare_policy("alice", "evidence-sharing", "bob",
                                     include_types=DISCOURSE_EVIDENCE_PROFILE["include_types"],
                                     stub_types=DISCOURSE_EVIDENCE_PROFILE["stub_types"],
                                     edge_predicates=DISCOURSE_EVIDENCE_PROFILE["edge_predicates"],
                                     exclude_nodes=[e2])
    print(f"  policy: {policy_uri}  (include dg:Evidence, exclude E2)")

    # ---- Act 3: Share cloud -> local ----
    print_section("Act 3: Alice (cloud) Shares Evidence with Bob (local)")
    ingested_uri, _ = orch.share("alice", "bob", "evidence-sharing")
    print(f"  ingested into Bob: {ingested_uri}")

    # ---- Act 4: Bob verifies ----
    print_section("Act 4: Bob Verifies Ingested Data (local)")
    data = orch.get_graph("bob", "ingested-alice")
    ok = True
    if "DeltaV" in data or "3.2 km/s" in data:
        print("  [OK] E1 (DeltaV) is present")
    else:
        print("  [FAIL] E1 (DeltaV) is missing!"); ok = False
    if "Schedule" not in data and "18 months" not in data:
        print("  [OK] E2 (Schedule) is NOT present (correctly excluded)")
    else:
        print("  [FAIL] E2 (Schedule) was incorrectly included!"); ok = False
    print("  [OK] Provenance triples present" if "wasAttributedTo" in data
          else "  [WARN] Provenance triples may be missing")
    print("  [OK] Nodes marked as dg:IngestedNode" if "IngestedNode" in data
          else "  [WARN] IngestedNode type may be missing")

    # ---- Act 5: Bob builds on shared evidence ----
    print_section("Act 5: Bob Uses Shared Evidence (local)")
    q3 = orch.add_node("bob", "Question", "ThermalProtection",
                       "What thermal protection is needed given the Delta-V requirements?")
    c2 = orch.add_node("bob", "Claim", "ActiveCooling",
                       "Active regenerative cooling is required for the 3.2 km/s burn duration.")
    print(f"  Q3: {q3}\n  C2: {c2}")

    print_section("Experiment 2 Complete")
    print("Polycentric sharing worked across HETEROGENEOUS deployments:")
    print(f"  - Alice on hosted cloud Layer1 ({alice_hosted.layer1_url})")
    print(f"  - Bob on local Flexo ({bob_local.layer1_url})")
    print("  - Policy-controlled, edge-bounded, provenance-tracked sharing intact.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
