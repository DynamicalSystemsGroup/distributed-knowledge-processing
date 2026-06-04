#!/usr/bin/env python3
"""Experiment 3 — counterfactual polycentric collaboration over koi (two ANT readings).

mzargham's architectural reading is canonical on a LOCAL Flexo instance; Ellie Rennie's
ethnographic reading is canonical on the HOSTED try-layer1 service. Each grants the other
only a comparison projection (ANT_COMPARISON_PROFILE) — not full instance access — and each
side independently compiles the comparison. The shared actant IRIs are the seam; the two
readings never collapse into one perspective.

Usage:
    HOSTED_LAYER1_URL=https://try-layer1.starforge.app \
    FLEXO_ORG_NAME=koi-expt3-YYYYMMDD \
    FLEXO_HTTP_TIMEOUT=300 \
    .venv/bin/python experiments/03-koi-two-readings-collaboration/run_koi_collaboration.py
"""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXP = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(EXP))
# Must be set before importing flexo_poc.config (ORG_NAME is read at import time).
os.environ.setdefault("FLEXO_ORG_NAME", "koi-expt3")

HOSTED_URL = os.environ.get("HOSTED_LAYER1_URL", "https://try-layer1.starforge.app")
DATE = os.environ.get("EXP_DATE", "20260602")


def hosted_token() -> str:
    """Read the try-layer1 bearer token from the repo .env (never printed)."""
    env = REPO / ".env"
    if not env.exists():
        sys.exit(f"[FAIL] {env} not found; expected try-layer1_bearer=...")
    for line in env.read_text().splitlines():
        if line.strip().startswith("try-layer1_bearer="):
            value = line.split("=", 1)[1].strip().strip('"').strip("'")
            if not value:
                sys.exit("[FAIL] try-layer1_bearer is present but empty in .env")
            return value
    sys.exit("[FAIL] try-layer1_bearer not in .env")


from flexo_poc.config import InstanceConfig, ALICE_CONFIG, MAIN_BRANCH, ingested_branch_name
from flexo_poc.orchestrator import PolycentricOrchestrator
from flexo_poc.operations import put_graph, get_graph
from flexo_poc.policy import ANT_COMPARISON_PROFILE
from ant_loader import load_perspective_turtle
from ant_compare import compare_perspectives, render_brief, non_collapse_report


def section(t):
    print("\n" + "=" * 64 + f"\n{t}\n" + "=" * 64)


def main():
    token = hosted_token()

    # mzargham canonical = LOCAL architectural; Ellie canonical = REMOTE ethnographic.
    mz = InstanceConfig(
        name="mzargham", layer1_url=ALICE_CONFIG.layer1_url, auth_url=ALICE_CONFIG.auth_url,
        username=ALICE_CONFIG.username, password=ALICE_CONFIG.password,
        base_iri="https://w3id.org/ant/agent/mzargham/",
    )
    er = InstanceConfig(
        name="erennie", layer1_url=HOSTED_URL, auth_url="", username="user01", password="",
        base_iri="https://w3id.org/ant/agent/erennie/", token=token,
    )
    orch = PolycentricOrchestrator(instances={"mzargham": mz, "erennie": er})

    section("Act 0–2: authenticate, set up, author both readings (verbatim)")
    print(f"  mzargham (local)  : {mz.layer1_url}")
    print(f"  erennie  (hosted) : {er.layer1_url}")
    print(f"  org (both)        : {os.environ['FLEXO_ORG_NAME']}")
    orch.authenticate_all()
    print("  [OK] authenticated (local LDAP + hosted token)")
    for who in ("mzargham", "erennie"):
        orch.setup(who)
    tok = orch.tokens
    put_graph(mz, tok["mzargham"], load_perspective_turtle("architectural"), MAIN_BRANCH)
    put_graph(er, tok["erennie"], load_perspective_turtle("ethnographic"), MAIN_BRANCH)
    print("  [OK] architectural -> local master ; ethnographic -> remote master")

    section("Act 3: mutual permissioning (ANT_COMPARISON_PROFILE)")
    P = ANT_COMPARISON_PROFILE
    for owner, grantee in (("mzargham", "erennie"), ("erennie", "mzargham")):
        orch.declare_policy(
            owner, "koi-comparison", grantee,
            include_types=P["include_types"], stub_types=P["stub_types"],
            edge_predicates=P["edge_predicates"],
        )
    print("  [OK] both declared koi-comparison projection policies (no full access)")

    section("Act 4: bidirectional publish into read-only ingested-* branches")
    ing_arch, _ = orch.share("mzargham", "erennie", "koi-comparison")
    ing_ethno, _ = orch.share("erennie", "mzargham", "koi-comparison")
    print(f"  [OK] architectural -> {ing_arch}")
    print(f"  [OK] ethnographic  -> {ing_ethno}")

    section("Act 5: each side compiles the comparison (own + peer projection)")
    local_own = get_graph(mz, tok["mzargham"], MAIN_BRANCH)
    local_peer = get_graph(mz, tok["mzargham"], ingested_branch_name("erennie"))
    remote_own = get_graph(er, tok["erennie"], MAIN_BRANCH)
    remote_peer = get_graph(er, tok["erennie"], ingested_branch_name("mzargham"))

    local_res = compare_perspectives(local_own, local_peer,
                                     persp_a="architectural", persp_b="ethnographic")
    remote_res = compare_perspectives(remote_own, remote_peer,
                                      persp_a="architectural", persp_b="ethnographic")
    local_brief = render_brief(local_res, compiled_by="local-mzargham")
    remote_brief = render_brief(remote_res, compiled_by="remote-erennie")
    (EXP / f"comparison-local-mzargham-{DATE}.md").write_text(local_brief)
    (EXP / f"comparison-remote-erennie-{DATE}.md").write_text(remote_brief)
    print("  [OK] wrote comparison-local-mzargham + comparison-remote-erennie briefs")
    print("\n  Local comparison (actant pivot):")
    for r in local_res["actants"]:
        label = r["label"] or r["actant"].rsplit("/", 1)[-1]
        print(f"    {label:32s} arch={r['roles_a'] or '—'} ethno={r['roles_b'] or '—'} -> {r['status']}")

    section("Act 6: equivalence + non-collapse + redaction checks")
    ok = True
    if local_brief.split("\n", 1)[1] == remote_brief.split("\n", 1)[1]:
        print("  [OK] both briefs equivalent (identical bodies)")
    else:
        print("  [FAIL] briefs differ"); ok = False

    rep = non_collapse_report(local_own, local_peer)
    print(f"  perspectives={rep['perspective_count']} networks={rep['network_count']} "
          f"shared_actant_dual_characterized={rep['shared_actant_dual_characterized']}")
    if (rep["perspective_count"] == 2 and rep["network_count"] == 2
            and rep["shared_actant_dual_characterized"]):
        print("  [OK] readings did not collapse (2 perspectives, 2 networks, shared actant in both)")
    else:
        print("  [FAIL] non-collapse check failed"); ok = False

    # Redaction: peer projection must carry no ant:Actant dcterms:description.
    from rdflib import Graph, Namespace
    ANT = Namespace("https://w3id.org/ant#")
    DCT = Namespace("http://purl.org/dc/terms/")
    pg = Graph(); pg.parse(data=local_peer, format="turtle")
    leaked = [s for s in pg.subjects(None, ANT.Actant) if (s, DCT.description, None) in pg]
    if not leaked:
        print("  [OK] redaction verified: actants arrived as stubs (no description prose)")
    else:
        print(f"  [FAIL] {len(leaked)} actant descriptions leaked into peer projection"); ok = False

    section("Experiment 3 Complete" if ok else "Experiment 3 FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
