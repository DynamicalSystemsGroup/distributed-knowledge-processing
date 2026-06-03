# Scratch Notes — Experiment 1: Polycentric Sharing Demo

Raw observations captured while running `scripts/demo.py` end-to-end on 2026-06-02.
These get distilled into `README.md` (reproducibility guide) + `../README.md` (index/findings).

## Starting environment (2026-06-02)

- Host: macOS (Darwin 25.3.0), **arm64** (Apple Silicon), 32 GB RAM, 10 CPU.
- Docker runtime: **Colima 0.8.1** (NOT Docker Desktop — `Docker.app` absent). `docker` 28.1.1
  via Homebrew, active context `colima`. Daemon was **not running** at start.
- Python: system 3.9.7 (too old — package needs ≥3.10). `uv` 0.9.18 present. No `.venv`.
- No Flexo containers running.

## Blockers discovered before first run

1. **Missing `env/` directories.** `instances/instance-a/` and `instances/instance-b/` contained
   only `docker-compose.yml` + `mount/cluster.trig`. The compose files `env_file:` reference five
   `./env/*.env` files each, but `env/` is listed in `.gitignore`, so the files were never committed
   and are absent in this checkout. **Reconstructed** from
   `flexo-mms-deployment/docker-compose/env/*` with every internal hostname token rewritten to the
   instance-prefixed container name:
   - `openldap-server` → `instance-a-openldap-server`
   - `quad-server` → `instance-a-quad-server`
   - `minio-server` → `instance-a-minio-server`
   - `store-service` → `instance-a-store-service`
   - `layer1-service` → `instance-a-layer1-service`  (both as network host AND as the MMS root
     context IRI — confirmed correct because `mount/cluster.trig` seeds access-control graphs under
     `http://instance-a-layer1-service/`).
   - (Docker resolves `container_name` on user-defined networks, so these names resolve.)
   - `flexo-mms-jwt.env` has no hostnames → identical for both instances.
   - instance-b: same rewrite with `instance-b-` prefix.

2. **Fuseki heap = 8 GB each** (`flexo-mms-quad-store.env`: `-Xmx8192m -Xms8192m`). Two instances
   would demand 16 GB of heap just for the quad stores, plus ~10 other JVM/containers, under amd64
   **QEMU emulation** on arm64. **POC adaptation:** reduced to `-Xmx2048m -Xms512m` per instance —
   the demo dataset is a handful of triples, so 2 GB is ample. Documented as a deliberate deviation.

3. Colima daemon was stopped. Started with `colima start --cpu 6 --memory 16` (16 GB VM leaves
   headroom on the 32 GB host; 8 GB working set expected with reduced heaps).

## THE BIG ONE: QEMU vs Rosetta (root cause of all setup failures)

Setup failed repeatedly with `requests.exceptions.ReadTimeout` on layer1 writes
(`create_org`, `create_repo`, `create_branch`, `load_ontology`). Diagnosis trail:

1. Each failure left the instance's **Fuseki (quad-server) pinned at ~100% CPU** while
   everything else sat idle. A direct SPARQL query to the wedged Fuseki also hung (HTTP 000).
2. Fuseki logs showed the pattern clearly: SELECT/ASK queries return in ~20ms, but a specific
   `create_org` **UPDATE transaction never returns** — Fuseki spins forever on it.
3. It was **nondeterministic** — Alice's full setup (org/repo/branches/ontology) succeeded once,
   then the identical UPDATE hung on a later run. The UPDATE uses transitive property paths
   (`mms:implies*`, `rdfs:subClassOf*`).
4. Raising the client timeout 30/60 → 300s did NOT help: the operation *never completes*, so no
   timeout is long enough.

**Root cause:** the amd64 Flexo images were running under **QEMU TCG** emulation (`qemu-x86_64`
seen in `docker top`). Colima was `vmType: vz` but **`rosetta: false`**, so x86-64 was emulated by
QEMU, which has JIT/codegen bugs that nondeterministically hang the amd64 JVM on certain code paths.

**Fix:** enable **Rosetta** for x86-64 translation (host is M1 Max / macOS 26.3 → supported):
`colima delete && colima start --vm-type vz --vz-rosetta --cpu 6 --memory 16`. Rosetta replaces
QEMU TCG and is both faster and correct.

(The `HTTP_TIMEOUT` env-var change in `flexo_poc/config.py` is still a worthwhile robustness
improvement for slow stores, but it was NOT what fixed this — Rosetta was.)

## Timeline / observations

- Colima first start (qemu/vz, rosetta off): ~3 min provision.
- Image pulls (instance-a, first time): completed during background `up -d`; instance-b reused cache (fast).
- Service readiness: auth ~6-23s when uncontended; layer1 404 on `/` is normal (no root route).
- **Repeated Fuseki 100%-CPU wedge on layer1 UPDATE under QEMU** (see above) → switched to Rosetta.
- Under Rosetta: both auth services ready in **0-1s** (vs 6-23s under QEMU). JVM runs via
  `/mnt/lima-rosetta/rosetta` (confirmed with `docker top`).
- setup_instances.py (under Rosetta): **SUCCESS first try** — both instances org/repo/branches/
  ontology all `[OK]`. No Fuseki wedge.
- demo.py (under Rosetta): **SUCCESS first try.** All 4 verification checks passed:
  - `[OK] E1 (DeltaV) is present`
  - `[OK] E2 (Schedule) is NOT present (correctly excluded)`  ← edge-bounding worked
  - `[OK] Provenance triples present (prov:wasAttributedTo)`
  - `[OK] Nodes marked as dg:IngestedNode`
  Reached "Demo Complete". Ingested node on Bob: `evidence-9b1a59c5` typed both `dg:Evidence`
  and `dg:IngestedNode`. E2 (`evidence-b5d5dd5f`) absent. Ingest commit on Bob's
  `ingested-alice` branch.

## Summary of fixes needed (for reproducibility guide)

1. Reconstruct `instances/{a,b}/env/*.env` (gitignored, absent) with instance-prefixed hostnames.
2. Use `uv venv --python 3.12` (system Python 3.9 too old).
3. **Run Colima with Rosetta**: `colima start --vm-type vz --vz-rosetta` — without it, the amd64
   Fuseki nondeterministically hangs under QEMU. THIS is the critical one.
4. Reduce Fuseki heap 8192m → 2048m in `env/flexo-mms-quad-store.env` (two instances on one host).
5. (Optional) `FLEXO_HTTP_TIMEOUT` env var (now supported in config.py) for slow stores; not
   needed once on Rosetta.
