# Experiment 1 — Polycentric Sharing Demo: Reproducibility Guide

This experiment runs the polycentric discourse-graph demo end-to-end on **two independent Flexo
MMS instances** and verifies that policy-controlled, edge-bounded, provenance-tracked sharing works
across organizational boundaries.

**Scenario:** *Lunar Transfer Stage Propulsion Trade Study.* Alice (Systems Architecture, instance-a)
builds a discourse graph and shares only her `dg:Evidence` nodes with Bob (Propulsion Subsystem,
instance-b) — while deliberately withholding one proprietary evidence node (E2, the schedule/cost
constraint). Bob ingests the shared evidence with provenance and builds on it.

**Status:** ✅ Reproduced successfully on 2026-06-02 (Apple M1 Max, macOS 26.3, Colima + Rosetta).
Reference output: [run-output-20260602.log](run-output-20260602.log) (setup:
[setup-output-20260602.log](setup-output-20260602.log)).

---

## What this demonstrates

1. **Polycentric autonomy** — Alice and Bob run completely isolated Flexo stacks (separate Docker
   networks, quad stores, object stores, auth). No shared backend.
2. **Explicit policy** — Alice declares an `evidence-sharing` policy: include `dg:Evidence`, exclude
   node E2.
3. **Edge-bounding** — the export SPARQL `CONSTRUCT` only emits a discourse edge when *both*
   endpoints are permitted, so E2's `supports` edge to C1 is automatically withheld (not just E2).
4. **Provenance** — ingested triples are tagged `prov:wasAttributedTo`, `dg:ingestedAt`, and typed
   `dg:IngestedNode` in Bob's read-only `ingested-alice` branch.

---

## Prerequisites

- **Apple Silicon Mac** (this guide assumes arm64). Host used: M1 Max, 32 GB RAM, macOS 26.3.
- **Colima ≥ 0.8** and the Docker CLI (`brew install colima docker`). **Rosetta is mandatory**
  (see the critical note below). Docker Desktop would also work *if* it uses Rosetta for x86-64.
- **[uv](https://docs.astral.sh/uv/)** (the package needs Python ≥3.10; system Python 3.9 is too old).
- ~10 GB free disk for images; ~10 GB working RAM for the 12 containers.

> ### ⚠️ Critical: run the amd64 images under Rosetta, not QEMU
> All Flexo images are `linux/amd64` only. Under **QEMU** emulation, the amd64 Fuseki (Jena)
> **nondeterministically hangs at 100% CPU** on certain SPARQL UPDATE transactions (the access-control
> writes that use transitive property paths like `mms:implies*`), which makes setup fail with read
> timeouts. Running under **Rosetta** eliminates this. Start Colima with `--vm-type vz --vz-rosetta`.

---

## Directory contents

```
01-polycentric-sharing-demo/
├── README.md                       ← this file
├── NOTES.md                        ← raw run notes / full diagnostic trail
├── setup-output-20260602.log       ← reference output of setup_instances.py
└── run-output-20260602.log         ← reference output of demo.py (the verified run)
```

The inputs live in the repo, not here: instance configs under [instances/](../../instances/),
orchestration package under [flexo_poc/](../../flexo_poc/), scripts under [scripts/](../../scripts/).

---

## One-time setup (from a fresh checkout)

The instance `env/` directories are **gitignored** and therefore absent in a fresh clone. They must
be reconstructed (this checkout already has them — skip if `instances/instance-a/env/` exists). Each
`env/*.env` is the corresponding file from
[flexo-mms-deployment/docker-compose/env/](../../flexo-mms-deployment/docker-compose/env/) with every
internal hostname rewritten to the instance-prefixed container name (`quad-server` →
`instance-a-quad-server`, `layer1-service` → `instance-a-layer1-service`, etc.) and the Fuseki heap
reduced (`-Xmx8192m` → `-Xmx2048m`) so two stacks fit on one host. The `layer1-service` token must
also be used as the MMS root context to match the IRIs seeded in `mount/cluster.trig`.

---

## Quick start

```bash
cd distributed-knowledge-processing

# 1. Colima WITH ROSETTA (recreate if it was started without it)
colima start --vm-type vz --vz-rosetta --cpu 6 --memory 16

# 2. Python env (uv fetches Python 3.12)
uv venv --python 3.12
uv pip install -e ".[dev]"

# 3. Start both Flexo instances (first run pulls ~6 images)
docker compose -f instances/instance-a/docker-compose.yml up -d
docker compose -f instances/instance-b/docker-compose.yml up -d

# 4. Wait until both auth services return a token (a second or two under Rosetta)
curl -s -u user01:password1 http://localhost:8082/login   # Alice
curl -s -u user01:password1 http://localhost:8182/login   # Bob

# 5. Set up org/repo/branches/ontology on both
.venv/bin/python scripts/setup_instances.py

# 6. Run the demo
.venv/bin/python scripts/demo.py

# 7. (optional) tear down
docker compose -f instances/instance-a/docker-compose.yml down
docker compose -f instances/instance-b/docker-compose.yml down
```

### Timing reference (M1 Max, Colima + Rosetta, 2026-06-02)

| Phase | Duration |
| --- | --- |
| Colima start (VM already provisioned) | ~5 s |
| Both stacks `up -d` (images cached) | ~10 s |
| Auth services ready | ~1 s |
| `setup_instances.py` (both instances) | a few seconds |
| `demo.py` end-to-end | a few seconds |

First-ever run adds image-pull time. Under **QEMU** instead of Rosetta, auth alone took 6–23 s and
setup failed entirely (see Troubleshooting).

---

## Expected output (success criteria)

`demo.py` self-verifies in **Act 4** and must print all four:

```
  [OK] E1 (DeltaV) is present
  [OK] E2 (Schedule) is NOT present (correctly excluded)
  [OK] Provenance triples present (prov:wasAttributedTo)
  [OK] Nodes marked as dg:IngestedNode
```

and finish at `Demo Complete`. In the verified run, Bob's `ingested-alice` branch contained
`evidence-9b1a59c5` typed both `dg:Evidence` and `dg:IngestedNode`, with E2 (`evidence-b5d5dd5f`)
absent — confirming both node-level exclusion and edge-bounding.

---

## Troubleshooting

### Setup fails with `ReadTimeout` / a quad-server pinned at 100% CPU
You are running under **QEMU**, not Rosetta. Confirm with:
```bash
docker top instance-a-layer1-service | grep -o 'rosetta\|qemu'   # want: rosetta
docker stats --no-stream | grep quad                              # a wedged Fuseki shows ~100%
```
Fix: recreate Colima with Rosetta — `colima stop && colima start --vm-type vz --vz-rosetta`. Note
Colima had `vmType: vz` but `rosetta: false` by default here, which still routes amd64 through QEMU.

### A Fuseki is already wedged
Because Fuseki is started with `--file=cluster.trig` (in-memory), restarting it is a clean reset:
`docker compose -f instances/instance-a/docker-compose.yml restart`. `setup_instances.py` is
idempotent (org/repo/branch creates tolerate HTTP 409; ontology load is an idempotent graph PUT),
so just re-run it.

### Auth `/login` returns 500 with `HttpRequestTimeoutException ... /ds/sparql`
The auth service's group-lookup query to its Fuseki timed out — almost always a wedged/cold Fuseki
(see above). Restart that instance's stack and retry.

### `python: command not found` / `requires-python >=3.10`
Use the venv interpreter explicitly: `.venv/bin/python ...`. The repo's system Python may be 3.9.

### Slow but progressing stores
`flexo_poc` honors `FLEXO_HTTP_TIMEOUT` (seconds, default 60) for all API calls — raise it if a
store is legitimately slow. This does **not** rescue a hung (spinning) Fuseki; only Rosetta does.
