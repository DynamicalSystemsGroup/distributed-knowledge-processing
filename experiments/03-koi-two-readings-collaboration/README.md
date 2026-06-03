# Experiment 3 — koi: two ANT readings, collaborative comparison

A counterfactual polycentric collaboration over a **real** dataset: the two
Actor-Network-Theory readings of the **koi** field site from the sibling repo
[`ant-rdf`](https://github.com/mzargham/ant-rdf). mzargham's **architectural** reading is
canonical on a **local** Flexo instance; Ellie Rennie's **ethnographic** reading is canonical on
the **hosted try-layer1** service. Each grants the other only a *comparison projection* of their
reading — not full instance access — and each side independently compiles the comparative analysis.

**Status:** ✅ Reproduced 2026-06-02. Reference output: [run-output-20260602.log](run-output-20260602.log);
briefs: [comparison-local-mzargham-20260602.md](comparison-local-mzargham-20260602.md),
[comparison-remote-erennie-20260602.md](comparison-remote-erennie-20260602.md).

---

## The seam: common referents, distinct readings

This experiment turns on a property of the ant-rdf ontology: **actants are perspective-agnostic
common referents** (the same IRI `…/cases/koi/actant/<slug>` is referenced by both readings), while
the **divergent readings live entirely in perspective-scoped `ant:Characterization`s** (each carrying
`ant:assignsRole` + `ant:invarianceCriterion` + `ant:perPractice` + `ant:withinNetwork`) and per-reading
`ant:Network` / `ant:Translation` / `ant:Perspective` IRIs.

A shared actant IRI therefore **cannot collapse the readings** — nothing contradictory is asserted
*on the actant*; the contrast is in the characterizations, grouped by `ant:withinNetwork`. The
comparison join is:

```
actant  ←ant:characterizes←  characterization  →ant:withinNetwork→  perspective-network
(shared referent)                                                   (architectural | ethnographic)
```

No `owl:sameAs`, no alignment predicate, no new terms — the existing ontology already supports
"common referents, distinct readings." The ant-rdf ontology and koi data are treated as **immutable
givens**: they are loaded verbatim and never edited.

## Topology

```
mzargham (LOCAL Flexo, Rosetta)            Ellie Rennie (REMOTE try-layer1)
canonical: architectural reading           canonical: ethnographic reading
        |  publish ANT_COMPARISON_PROFILE projection ─►  ingested-mzargham (read-only)
  ingested-erennie (read-only) ◄─ publish ANT_COMPARISON_PROFILE projection
        |                                            |
  compile comparison brief                    compile comparison brief
        └──────────── diff → equivalent ─────────────┘
```

Non-collapse is enforced three ways: actant IRIs stay **verbatim** (the join); the peer's reading
lands in a read-only `ingested-*` branch and the merged comparison view is assembled **client-side**
(rdflib) — the two perspectives never fuse; and **no merged perspective is written back** — the
comparison is a derived view (a brief), so each instance keeps exactly its own one reading.

## What is shared ("just enough, not full access")

The `ANT_COMPARISON_PROFILE` (in [flexo_poc/policy.py](../../flexo_poc/policy.py)) shares the
perspective-scoped *structure* needed to compile the comparison and **withholds prose/detail**:

- **Shared in full:** `ant:Perspective` (holder, grounding practice), `ant:Network`, `ant:Translation`
  + 4 moments, `ant:Characterization` (role, invariance, practice, network).
- **Shared as stubs only** (`rdf:type` + `rdfs:label`): `ant:Actant`, `ant:Practice` — so **no actant
  description prose** leaves the instance.
- **Never loaded, so never shared:** uploads / field notes / raw materials.

The peer's copy is a read-only, provenance-tagged `ingested-*` branch (`prov:wasAttributedTo` the
peer agent, `dg:ingestedAt`, `rdf:type dg:IngestedNode`).

## Prerequisites

- Local Flexo `instance-a` running under Colima + Rosetta (see
  [Experiment 1](../01-polycentric-sharing-demo/README.md)).
- The Python env (`uv venv --python 3.12 && uv pip install -e ".[dev]"`).
- The sibling repo `/Users/z/Documents/GitHub/ant-rdf` present (read-only source).
- A try-layer1 bearer token in the repo `.env` (git-ignored): `try-layer1_bearer=eyJ...`.
- The hosted base URL (default `https://try-layer1.starforge.app`).

> The token is read from `.env` at runtime and is **never printed or written to the log**.

## Quick start

```bash
cd distributed-knowledge-processing
docker compose -f instances/instance-a/docker-compose.yml up -d   # local Flexo

HOSTED_LAYER1_URL=https://try-layer1.starforge.app \
FLEXO_ORG_NAME=koi-expt3-$(date +%Y%m%d) \
EXP_DATE=$(date +%Y%m%d) \
FLEXO_HTTP_TIMEOUT=300 \
.venv/bin/python experiments/03-koi-two-readings-collaboration/run_koi_collaboration.py
```

Offline unit tests (loader + comparator, no Flexo):

```bash
.venv/bin/pytest experiments/03-koi-two-readings-collaboration/tests/ -q
```

## Expected output (success criteria)

Act 6 must print all of:

```
  [OK] both briefs equivalent (identical bodies)
  perspectives=2 networks=2 shared_actant_dual_characterized=True
  [OK] readings did not collapse (2 perspectives, 2 networks, shared actant in both)
  [OK] redaction verified: actants arrived as stubs (no description prose)
```

and the actant pivot:

| Actant | architectural | ethnographic | Status |
| --- | --- | --- | --- |
| beneficiary-org-members | Intermediary | Mediator | **diverge** |
| integration-teams | Mediator | Intermediary | **diverge** |
| research-collaborators | Mediator | Mediator | **converge** |
| chief-engineer | Spokesperson | — | single-frame |
| forget-general | Intermediary | — | single-frame |
| ethics-committees | — | ObligatoryPassagePoint | single-frame |
| ethnographers | — | Mediator, Spokesperson | single-frame |
| forget-metagov | — | Mediator, Spokesperson | single-frame |

## Findings

- **The seam works across instances.** Two readings sharing actant IRIs were compared across a
  local and a cloud Flexo instance and stayed distinct (2 perspectives, 2 networks; a shared actant
  carries roles from both, distinguishable by `withinNetwork`). Both sides derive the **same**
  comparison from (own reading + peer projection) — confirmed by equal brief bodies.
- **Policy-projected sharing preserves analysis while withholding prose.** Actants/practices crossed
  as stubs; no actant description prose entered either `ingested-*` branch.
- **The generalized sharing policy carried a third, unrelated ontology** (material-semiotics `ant:`)
  with no changes to the mechanism beyond selecting a profile — validating the Approach-B
  generalization (Experiments 1–2 use `DISCOURSE_EVIDENCE_PROFILE`; this uses `ANT_COMPARISON_PROFILE`).

### Ontology / data feedback (captured, not patched)

Per the experiment's premise, observations about the source data are recorded as feedback rather
than fixed:

- **Analysis prose shares one predicate with structural description.** Actants, characterizations,
  and networks all use `dcterms:description`, so a "share structure, not prose" policy cannot redact
  at predicate granularity without type scoping. Stub-by-type (`stub_types=[ant:Actant, ant:Practice]`)
  is the pragmatic workaround; a data-side convention (a distinct predicate for analyst prose) would
  let policies redact more precisely.
- **`data-set` is a shared referent characterized in neither reading.** The KOI data set appears as an
  `ant:Actant` in both perspectives but carries no `ant:Characterization` in either, so it is pure
  common ground and does not appear in the role pivot. Whether the comparison should surface
  shared-but-uncharacterized referents is a presentation choice for the compiler.

## Files

- [run_koi_collaboration.py](run_koi_collaboration.py) — the acts 0–6 driver.
- [ant_loader.py](ant_loader.py) — loads koi perspectives verbatim from ant-rdf.
- [ant_compare.py](ant_compare.py) — seam-aware comparator + non-collapse report + brief renderer.
- [tests/test_ant_compare.py](tests/test_ant_compare.py) — offline loader + comparator tests.
