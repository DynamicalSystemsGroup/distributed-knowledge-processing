#!/usr/bin/env python3
"""Set up Flexo MMS instances for the polycentric discourse graph POC.

This script:
1. Authenticates to both instances
2. Creates the org/repo/branch structure
3. Loads the discourse graph ontologies

Prerequisites:
- Both Flexo instances must be running
- Instance A: http://localhost:8080 (auth: 8082)
- Instance B: http://localhost:8180 (auth: 8182)

Usage:
    python scripts/setup_instances.py
"""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from flexo_poc.orchestrator import PolycentricOrchestrator
from flexo_poc.auth import AuthError
from flexo_poc.operations import FlexoError


def main():
    print("=" * 60)
    print("Polycentric Discourse Graph - Instance Setup")
    print("=" * 60)
    print()

    orchestrator = PolycentricOrchestrator()

    # Authenticate to both instances
    print("Authenticating to instances...")
    try:
        orchestrator.authenticate_all()
        print("  [OK] Alice (instance-a) authenticated")
        print("  [OK] Bob (instance-b) authenticated")
    except AuthError as e:
        print(f"  [FAIL] Authentication failed: {e}")
        print()
        print("Make sure both Flexo instances are running:")
        print("  docker-compose -f instances/instance-a/docker-compose.yml up -d")
        print("  docker-compose -f instances/instance-b/docker-compose.yml up -d")
        sys.exit(1)

    print()

    # Set up Alice's instance
    print("Setting up Alice's instance (instance-a)...")
    try:
        orchestrator.setup("alice")
        print("  [OK] Org 'discourse' created")
        print("  [OK] Repo 'knowledge' created")
        print("  [OK] Branches created (main, policies, ontology)")
        print("  [OK] Ontologies loaded")
    except FlexoError as e:
        print(f"  [FAIL] Setup failed: {e}")
        sys.exit(1)

    print()

    # Set up Bob's instance
    print("Setting up Bob's instance (instance-b)...")
    try:
        orchestrator.setup("bob")
        print("  [OK] Org 'discourse' created")
        print("  [OK] Repo 'knowledge' created")
        print("  [OK] Branches created (main, policies, ontology)")
        print("  [OK] Ontologies loaded")
    except FlexoError as e:
        print(f"  [FAIL] Setup failed: {e}")
        sys.exit(1)

    print()
    print("=" * 60)
    print("Setup complete!")
    print("=" * 60)
    print()
    print("Next steps:")
    print("  1. Run the demo: python scripts/demo.py")
    print("  2. Or use the orchestrator interactively:")
    print()
    print("     from flexo_poc.orchestrator import PolycentricOrchestrator")
    print("     orchestrator = PolycentricOrchestrator()")
    print("     orchestrator.authenticate_all()")
    print()


if __name__ == "__main__":
    main()
