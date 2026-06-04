# Experiments — Polycentric Knowledge Processing

This directory holds reproducible experiments for the polycentric knowledge-processing POC, each
with its own reproducibility guide, captured reference output, and learnings. The practice mirrors
the experiments structure in
[flexo-conflict-resolution-policy-research](https://github.com/Open-MBEE/flexo-conflict-resolution-policy-research)
(top-level index + per-experiment `README.md` + dated `run-output-*.log`).

Each experiment directory contains:
- `README.md` — reproducibility guide (prerequisites, exact commands, expected output, troubleshooting)
- `run-output-YYYYMMDD.log` — captured output from a verified run
- `NOTES.md` — raw run notes and the full diagnostic trail (kept for provenance)

## Experiment Index

| # | Name | Stack | Key question | Status | Log |
| --- | --- | --- | --- | --- | --- |
| 1 | [Polycentric sharing demo](01-polycentric-sharing-demo/) | 2× Flexo MMS (Alice + Bob), Colima/Rosetta | Can one agent share policy-bounded, provenance-tracked evidence with another autonomous instance? | ✅ Reproduced 2026-06-02 | [log](01-polycentric-sharing-demo/run-output-20260602.log) |
| 2 | [Hybrid cloud + local sharing](02-hybrid-cloud-local-sharing/) | hosted try-layer1 (Alice) + local Flexo (Bob) | Do the same sharing semantics hold across heterogeneous deployments (cloud + local, token vs LDAP auth)? | ✅ Reproduced 2026-06-02 | [log](02-hybrid-cloud-local-sharing/run-output-20260602.log) |
| 3 | [koi: two ANT readings, collaborative compare](03-koi-two-readings-collaboration/) | local Flexo (architectural) + hosted try-layer1 (ethnographic) | Can two readings sharing actant IRIs be compared across instances without collapsing into one perspective, sharing only a projection? | ✅ Reproduced 2026-06-02 | [log](03-koi-two-readings-collaboration/run-output-20260602.log) |

## Findings

### Experiment 3 — Common referents, distinct readings (the seam), via a generalized policy

Two real ANT readings of the koi field site — mzargham's *architectural* (local) and Ellie Rennie's
*ethnographic* (hosted try-layer1) — were collaboratively compared while each shared only a
projection of their reading. The two readings legitimately share actant IRIs; the comparison joins on
those shared referents while keeping the readings distinct via perspective-scoped characterizations
(`ant:withinNetwork`). Both sides independently derived the **same** comparison (equal brief bodies);
the merged view kept **2 perspectives / 2 networks** with a shared actant characterized in both (no
collapse); and actant prose was redacted (stubs only). Findings: **diverge** on
`beneficiary-org-members` and `integration-teams`, **converge** on `research-collaborators`,
single-frame actants per reading. This also validated the **generalized sharing policy** (Approach B):
a third, unrelated ontology (`ant:`) flowed through the same mechanism by selecting
`ANT_COMPARISON_PROFILE` — Experiments 1–2 use `DISCOURSE_EVIDENCE_PROFILE`. Ontology feedback (e.g.
analysis prose sharing `dcterms:description` with structural description) is recorded in the
experiment README, not patched. See [03-koi-two-readings-collaboration](03-koi-two-readings-collaboration/).

### Experiment 1 — Polycentric sharing works as designed

Running [scripts/demo.py](../scripts/demo.py) across two fully isolated Flexo MMS instances confirmed
the core polycentric mechanics end-to-end (lunar-transfer propulsion trade-study scenario):

- **Autonomy holds.** Alice (instance-a, `:8080`) and Bob (instance-b, `:8180`) ran with separate
  Docker networks, quad stores, object stores, and auth — no shared backend. IRIs are
  instance-scoped (`http://instance-a-layer1-service/…` vs `…instance-b…`).
- **Policy-controlled export is selective.** Alice's `evidence-sharing` policy (include
  `dg:Evidence`, exclude node E2 "Schedule") exported E1 (Delta-V) to Bob but **not** E2 — verified
  in Bob's ingested data.
- **Edge-bounding protects coupled data automatically.** The export `CONSTRUCT` only emits a
  discourse edge when *both* endpoints are permitted, so E2's `supports`→C1 edge was withheld
  without being named — exclusion propagates through the graph structure, not just node-by-node.
- **Provenance crosses the boundary.** Ingested triples on Bob's read-only `ingested-alice` branch
  were typed `dg:IngestedNode` and attributed with `prov:wasAttributedTo` + `dg:ingestedAt`.

All four of the demo's built-in `[OK]` checks passed.

### Experiment 2 — Sharing semantics are deployment-independent

Repeating the scenario with Alice on the **hosted try-layer1 cloud service** (bearer-token auth) and
Bob on **local Flexo** (LDAP login) produced **identical** results — edge-bounded export, E2
excluded, provenance attached — on the **first try**. The cloud↔local, token↔LDAP differences were
absorbed entirely by a new optional `InstanceConfig.token` field; nothing else in the orchestration
changed. Putting one center on a hosted Layer1 also sidesteps local amd64 emulation completely, so
that half of the system is faster and more reliable. This strengthens the polycentric claim: the two
collaborating centers can be genuinely heterogeneous infrastructure. See
[02-hybrid-cloud-local-sharing](02-hybrid-cloud-local-sharing/).

### Operational finding — Rosetta vs QEMU is decisive for Flexo on Apple Silicon

The Flexo images are `linux/amd64` only. Under **QEMU TCG** emulation, the amd64 Fuseki
nondeterministically **hangs at 100% CPU** on certain SPARQL UPDATE transactions (the access-control
writes using transitive property paths such as `mms:implies*`), causing `setup_instances.py` to fail
with read timeouts — and a request killed mid-write leaves Fuseki spinning indefinitely. Switching
Colima to **Apple Virtualization + Rosetta** (`--vm-type vz --vz-rosetta`) eliminated the hangs and
cut JVM startup from 6–23 s to ~1 s. Note Colima defaulted to `vmType: vz` but `rosetta: false`,
which still routes amd64 through QEMU — Rosetta must be enabled explicitly.

### Repo gaps surfaced while reproducing

- The instances' `env/` directories are **gitignored**, so they are absent in a fresh clone and must
  be reconstructed from the upstream deployment env files with instance-prefixed hostnames. (Fixed
  for this checkout.)
- `flexo_poc` hard-coded HTTP timeouts (30/60 s); these are now centralized to a single
  `FLEXO_HTTP_TIMEOUT`-tunable constant in [flexo_poc/config.py](../flexo_poc/config.py) (default 60).
- Fuseki heap was 8 GB per instance; reduced to 2 GB per instance to fit two stacks on one host.

## How to Reproduce

See the per-experiment guide: [01-polycentric-sharing-demo/README.md](01-polycentric-sharing-demo/README.md).
TL;DR (Apple Silicon):

```bash
colima start --vm-type vz --vz-rosetta --cpu 6 --memory 16
uv venv --python 3.12 && uv pip install -e ".[dev]"
docker compose -f instances/instance-a/docker-compose.yml up -d
docker compose -f instances/instance-b/docker-compose.yml up -d
.venv/bin/python scripts/setup_instances.py
.venv/bin/python scripts/demo.py
```
