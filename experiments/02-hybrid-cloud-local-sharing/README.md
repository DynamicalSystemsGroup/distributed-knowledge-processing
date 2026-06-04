# Experiment 2 — Hybrid Polycentric Sharing (cloud Alice + local Bob)

This experiment repeats the polycentric sharing scenario from
[Experiment 1](../01-polycentric-sharing-demo/), but with the two centers on **genuinely
heterogeneous deployments**: Alice runs on the **hosted try-layer1 cloud service** (bearer-token
auth) and Bob runs on the **local Flexo instance-b** (LDAP `/login`). Evidence flows cloud → local.

This is arguably a stronger demonstration of *polycentricity* than Experiment 1: the two "centers"
are operated by different infrastructure with different auth, yet collaborate under an explicit,
edge-bounded, provenance-tracked sharing policy.

**Status:** ✅ Reproduced successfully on 2026-06-02 (first try).
Reference output: [run-output-20260602.log](run-output-20260602.log).

---

## Topology

```
Alice (center 1)                         Bob (center 2)
hosted cloud Layer1                      local Flexo (Rosetta)
https://try-layer1.starforge.app         http://localhost:8180
bearer-token auth                        LDAP /login (user01/password1)
        |                                        ^
        |   policy: include dg:Evidence,         |
        |           exclude E2 (Schedule)        |
        +----- export (edge-bounded CONSTRUCT) --+
               + provenance -> Bob's ingested-alice branch
```

Both sides use the same run-unique org (`FLEXO_ORG_NAME`, e.g. `discourse-expt2-20260602`) so the
shared multi-tenant hosted service is not polluted.

---

## Prerequisites

- Everything from [Experiment 1](../01-polycentric-sharing-demo/README.md) **for the local Bob side
  only** — i.e. Colima + Rosetta and `instance-b` running locally. (instance-a is not needed.)
- The Python env (`uv venv --python 3.12 && uv pip install -e ".[dev]"`).
- A **bearer token** for the hosted service, in the repo `.env` (git-ignored) as:
  ```
  try-layer1_bearer=eyJ...
  ```
- The hosted base URL (default `https://try-layer1.starforge.app`).

> The token is read from `.env` at runtime and is **never printed or written to the log**.

---

## Package changes this experiment relies on

Two small, backward-compatible additions to `flexo_poc` (defaults preserve Experiment 1 behavior):

1. **Static-token auth** — `InstanceConfig` gained an optional `token` field
   ([config.py](../../flexo_poc/config.py)). If set, [auth.py](../../flexo_poc/auth.py) returns it
   directly and skips the `/login` LDAP flow. Local Bob leaves `token=None` and still logs in.
2. **Run-unique org** — `ORG_NAME` is now `os.environ.get("FLEXO_ORG_NAME", "discourse")`
   ([config.py](../../flexo_poc/config.py)), so a shared/hosted Layer1 can use a per-run org and
   avoid colliding with existing data.

The hybrid wiring itself lives in [run_hybrid_demo.py](run_hybrid_demo.py), which builds an Alice
(hosted, token) config + Bob (local, login) config and drives the existing
`PolycentricOrchestrator`.

---

## Quick start

```bash
cd distributed-knowledge-processing

# local Bob must be running (see Experiment 1)
docker compose -f instances/instance-b/docker-compose.yml up -d

HOSTED_LAYER1_URL=https://try-layer1.starforge.app \
FLEXO_ORG_NAME=discourse-expt2-$(date +%Y%m%d) \
FLEXO_HTTP_TIMEOUT=120 \
.venv/bin/python experiments/02-hybrid-cloud-local-sharing/run_hybrid_demo.py
```

---

## Expected output (success criteria)

Act 4 must print all four checks against Bob's local `ingested-alice` branch:

```
  [OK] E1 (DeltaV) is present
  [OK] E2 (Schedule) is NOT present (correctly excluded)
  [OK] Provenance triples present
  [OK] Nodes marked as dg:IngestedNode
```

and finish at `Experiment 2 Complete` (exit 0).

---

## Result & comparison to Experiment 1

| Aspect | Exp 1 (both local) | Exp 2 (hybrid) |
| --- | --- | --- |
| Alice backend | local Flexo (Rosetta) | hosted try-layer1 (cloud) |
| Alice auth | LDAP `/login` | static bearer token |
| Local stacks needed | 2 (12 containers) | 1 (6 containers) |
| Emulation pain | required Rosetta fix first | none on Alice's side |
| Sharing semantics | edge-bounded + provenance ✓ | identical ✓ |
| First-try success | no (after Rosetta switch) | **yes** |

**Finding:** the polycentric sharing semantics are **deployment-independent** — the exact same
policy/edge-bounding/provenance behavior holds whether a center is local or cloud. Using a hosted
Layer1 for one center also sidesteps local amd64 emulation entirely, making the run faster and more
reliable. The bearer-token vs LDAP-login difference is fully absorbed by the `InstanceConfig.token`
field; nothing else in the orchestration changed.

---

## Notes / troubleshooting

- **The hosted service is shared/multi-tenant** (root context `http://layer1-service/`, with
  pre-existing orgs like `sysmlv2`). Always use a unique `FLEXO_ORG_NAME`; re-runs are safe because
  org/repo/branch creates tolerate HTTP 409 and the ontology load is an idempotent graph PUT.
- **Latency**: hosted calls ran ~1–7 s each (network + server) — slower per-call than warm local
  Rosetta but far more reliable than QEMU. `FLEXO_HTTP_TIMEOUT=120` is comfortable headroom.
- **Token hygiene**: the token lives only in `.env` (git-ignored). If it leaks into a shell history
  or a log, rotate it. The script intentionally avoids printing it.
