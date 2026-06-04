#!/usr/bin/env python3
"""Demonstration of polycentric discourse graph sharing.

This script demonstrates the lunar transfer stage propulsion trade study
scenario from the original POC, now running on two independent Flexo instances.

The demo shows:
1. Alice builds her discourse graph (Questions, Claims, Evidence, Decisions)
2. Alice declares a sharing policy for Bob
3. Alice shares evidence with Bob (with edge-bounding)
4. Bob ingests the shared data with provenance
5. Bob uses the shared evidence in his own decisions

Prerequisites:
- Run setup_instances.py first
- Both Flexo instances must be running

Usage:
    python scripts/demo.py
"""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from flexo_poc.orchestrator import PolycentricOrchestrator
from flexo_poc.auth import AuthError
from flexo_poc.operations import FlexoError
from flexo_poc.policy import DISCOURSE_EVIDENCE_PROFILE


def print_section(title: str):
    """Print a section header."""
    print()
    print("=" * 60)
    print(title)
    print("=" * 60)
    print()


def main():
    print_section("Polycentric Discourse Graph Demo")
    print("Scenario: Lunar Transfer Stage Propulsion Trade Study")
    print()
    print("Alice (Systems Architecture) builds a discourse graph about")
    print("propulsion architecture selection and shares evidence with")
    print("Bob (Propulsion Subsystem) who uses it in his own analysis.")
    print()

    # Initialize orchestrator
    orchestrator = PolycentricOrchestrator()

    # Authenticate
    print("Authenticating...")
    try:
        orchestrator.authenticate_all()
        print("  [OK] Both instances authenticated")
    except AuthError as e:
        print(f"  [FAIL] {e}")
        print("  Run setup_instances.py first and ensure instances are running.")
        sys.exit(1)

    # =========================================================================
    # ACT 1: Alice builds her discourse graph
    # =========================================================================
    print_section("Act 1: Alice Builds Her Discourse Graph")

    print("Creating Question Q1: Propulsion Architecture...")
    q1 = orchestrator.add_node(
        "alice",
        "Question",
        "PropArch",
        "What propulsion architecture minimizes total system mass for the lunar transfer stage?",
    )
    print(f"  Created: {q1}")

    print()
    print("Creating Claim C1: Chemical Bipropellant Baseline...")
    c1 = orchestrator.add_node(
        "alice",
        "Claim",
        "ChemBiprop",
        "Chemical bipropellant (MMH/NTO) is the baseline architecture due to heritage and TRL.",
    )
    print(f"  Created: {c1}")

    print()
    print("Creating Evidence E1: Delta-V Budget...")
    e1 = orchestrator.add_node(
        "alice",
        "Evidence",
        "DeltaV",
        "Delta-V budget: 3.2 km/s required for TLI + LOI maneuvers.",
    )
    print(f"  Created: {e1}")

    print()
    print("Creating Evidence E2: Schedule Constraint (will be hidden from Bob)...")
    e2 = orchestrator.add_node(
        "alice",
        "Evidence",
        "Schedule",
        "Development schedule constraint: 18 months, cost ceiling $50M.",
    )
    print(f"  Created: {e2}")

    print()
    print("Creating Decision D1: Architecture Selection...")
    d1 = orchestrator.add_node(
        "alice",
        "Decision",
        "ArchDecision",
        "Selected chemical bipropellant based on mass analysis and heritage.",
    )
    print(f"  Created: {d1}")

    # Add decision status
    orchestrator.add_literal("alice", d1, "eng:decisionStatus", "provisional")

    print()
    print("Creating Question Q2: Nozzle Material (opened by D1)...")
    q2 = orchestrator.add_node(
        "alice",
        "Question",
        "NozzleMaterial",
        "Which nozzle material minimizes erosion while meeting mass targets?",
    )
    print(f"  Created: {q2}")

    # Add edges
    print()
    print("Adding discourse edges...")
    orchestrator.add_edge("alice", e1, "dg:supports", c1)
    print(f"  E1 --supports--> C1")
    orchestrator.add_edge("alice", e1, "dg:informs", q1)
    print(f"  E1 --informs--> Q1")
    orchestrator.add_edge("alice", e2, "dg:supports", c1)
    print(f"  E2 --supports--> C1")
    orchestrator.add_edge("alice", d1, "eng:decision", q1)
    print(f"  D1 --decision--> Q1")
    orchestrator.add_edge("alice", d1, "eng:justification", c1)
    print(f"  D1 --justification--> C1")
    orchestrator.add_edge("alice", d1, "eng:opens", q2)
    print(f"  D1 --opens--> Q2")

    print()
    print("Alice's discourse graph:")
    print("  Q1 (PropArch)")
    print("    ^")
    print("    |--informs-- E1 (DeltaV)")
    print("    |            |")
    print("    |            +--supports--> C1 (ChemBiprop)")
    print("    |                           ^")
    print("    |                           |")
    print("    +--decision-- D1 -----------+--justification")
    print("                  |")
    print("                  +--opens--> Q2 (NozzleMaterial)")
    print()
    print("  [Hidden from Bob: E2 (Schedule) --supports--> C1]")

    # =========================================================================
    # ACT 2: Alice declares sharing policy
    # =========================================================================
    print_section("Act 2: Alice Declares Sharing Policy")

    print("Declaring policy 'evidence-sharing'...")
    print("  Include types: dg:Evidence")
    print(f"  Exclude nodes: {e2} (Schedule)")
    print()

    policy_uri = orchestrator.declare_policy(
        "alice",
        "evidence-sharing",
        "bob",
        include_types=DISCOURSE_EVIDENCE_PROFILE["include_types"],
        stub_types=DISCOURSE_EVIDENCE_PROFILE["stub_types"],
        edge_predicates=DISCOURSE_EVIDENCE_PROFILE["edge_predicates"],
        exclude_nodes=[e2],
    )
    print(f"  Created policy: {policy_uri}")

    # Show policy definition
    print()
    print("Policy definition (from Alice's policies branch):")
    policy = orchestrator.get_policy("alice", "evidence-sharing")
    print(f"  Grantee: {policy['grantee']}")
    print(f"  Source graph: {policy['source_graph']}")
    print(f"  Include types: {policy['include_types']}")
    print(f"  Exclude nodes: {policy['exclude_nodes']}")

    # =========================================================================
    # ACT 3: Alice shares with Bob
    # =========================================================================
    print_section("Act 3: Alice Shares Evidence with Bob")

    print("Executing share operation...")
    print("  1. Export from Alice based on policy")
    print("  2. Add provenance triples")
    print("  3. Ingest into Bob's ingested-alice branch")
    print()

    ingested_uri, sparql_query = orchestrator.share("alice", "bob", "evidence-sharing")

    print(f"  Ingested graph URI: {ingested_uri}")
    print()
    print("SPARQL CONSTRUCT query used for export:")
    print("-" * 40)
    # Print first 30 lines of query
    for i, line in enumerate(sparql_query.split("\n")[:30]):
        print(f"  {line}")
    if sparql_query.count("\n") > 30:
        print("  ...")
    print("-" * 40)

    # =========================================================================
    # ACT 4: Bob verifies what he received
    # =========================================================================
    print_section("Act 4: Bob Verifies Ingested Data")

    print("Fetching Bob's ingested-alice branch...")
    ingested_data = orchestrator.get_graph("bob", "ingested-alice")

    print()
    print("Ingested data (first 40 lines):")
    print("-" * 40)
    for i, line in enumerate(ingested_data.split("\n")[:40]):
        print(f"  {line}")
    if ingested_data.count("\n") > 40:
        print("  ...")
    print("-" * 40)

    print()
    print("Verification:")
    # Check E1 is present
    if "DeltaV" in ingested_data or "3.2 km/s" in ingested_data:
        print("  [OK] E1 (DeltaV) is present")
    else:
        print("  [FAIL] E1 (DeltaV) is missing!")

    # Check E2 is NOT present
    if "Schedule" not in ingested_data and "18 months" not in ingested_data:
        print("  [OK] E2 (Schedule) is NOT present (correctly excluded)")
    else:
        print("  [FAIL] E2 (Schedule) was incorrectly included!")

    # Check provenance
    if "wasAttributedTo" in ingested_data:
        print("  [OK] Provenance triples present (prov:wasAttributedTo)")
    else:
        print("  [WARN] Provenance triples may be missing")

    if "IngestedNode" in ingested_data:
        print("  [OK] Nodes marked as dg:IngestedNode")
    else:
        print("  [WARN] IngestedNode type may be missing")

    # =========================================================================
    # ACT 5: Bob uses shared evidence
    # =========================================================================
    print_section("Act 5: Bob Uses Shared Evidence")

    print("Bob creates his own discourse graph...")
    print()

    print("Creating Question Q3: Thermal Protection...")
    q3 = orchestrator.add_node(
        "bob",
        "Question",
        "ThermalProtection",
        "What thermal protection is needed for the nozzle given the Delta-V requirements?",
    )
    print(f"  Created: {q3}")

    print()
    print("Creating Claim C2: Active Cooling Required...")
    c2 = orchestrator.add_node(
        "bob",
        "Claim",
        "ActiveCooling",
        "Active regenerative cooling is required for the 3.2 km/s Delta-V burn duration.",
    )
    print(f"  Created: {c2}")

    # Note: In a full implementation, Bob would reference E1 from his ingested branch
    # For this demo, we show that Bob can build on the shared knowledge
    print()
    print("Bob's analysis builds on Alice's shared evidence:")
    print("  - E1 (Delta-V: 3.2 km/s) informs his thermal protection question")
    print("  - Bob can cite this evidence with full provenance to Alice")

    # =========================================================================
    # Summary
    # =========================================================================
    print_section("Demo Complete")

    print("Summary of polycentric sharing:")
    print()
    print("1. Alice and Bob operate INDEPENDENT Flexo instances")
    print("   - Alice: http://localhost:8080")
    print("   - Bob: http://localhost:8180")
    print()
    print("2. Alice EXPLICITLY declared what to share via policy")
    print("   - Included: dg:Evidence nodes")
    print("   - Excluded: E2 (Schedule) - proprietary information")
    print()
    print("3. Edge-bounding AUTOMATICALLY protected related data")
    print("   - E2's 'supports' edge to C1 was NOT exported")
    print("   - Only edges where BOTH endpoints are permitted are shared")
    print()
    print("4. Bob received data with PROVENANCE")
    print("   - prov:wasAttributedTo alice:agent")
    print("   - dg:ingestedAt <timestamp>")
    print("   - rdf:type dg:IngestedNode")
    print()
    print("5. Bob's ingested branch is IMMUTABLE")
    print("   - It's a read-only mirror of what Alice shared")
    print("   - To modify, Bob must copy to his local graph")
    print()
    print("This demonstrates POLYCENTRIC knowledge processing:")
    print("  - Each agent maintains full autonomy over their data")
    print("  - Sharing is explicit, policy-controlled, and auditable")
    print("  - Provenance tracks knowledge flow across organizational boundaries")


if __name__ == "__main__":
    main()
