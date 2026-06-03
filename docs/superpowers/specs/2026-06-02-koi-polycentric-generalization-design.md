# Design — Generalized Sharing Policies + Experiment 3 (koi, two ANT readings)

**Date:** 2026-06-02
**Status:** Draft for review
**Author:** mzargham (with Claude)

## Context

Experiments 1–2 demonstrated polycentric, policy-controlled, provenance-tracked sharing between
two Flexo MMS instances using the project's *discourse-graph* ontology (`dg:`/`eng:`). The sharing
machinery in [flexo_poc/policy.py](../../../flexo_poc/policy.py) is **hard-wired** to that ontology:
a fixed `DISCOURSE_PREDICATES` set and an export `CONSTRUCT` that only knows about discourse types
and edges.

Experiment 3 introduces a genuinely different, real dataset: the **koi field site** from
[`/Users/z/Documents/GitHub/ant-rdf`](https://github.com/mzargham/ant-rdf), analysed as two distinct
Actor-Network-Theory readings — **architectural** (held by mzargham, practice *protocol-design*) and
**ethnographic** (held by Ellie Rennie, practice *participatory-digital-ethnography*). We want a
**counterfactual collaborative build**: mzargham's reading canonical on a **local** Flexo instance,
Ellie's reading canonical on the **hosted try-layer1** service, each granting the other *just enough*
access to compile a comparative analysis — but **not** full detailed access to the other's instance.

The discourse-specific policy cannot express an ANT projection. Per the project's premise (*the point
of experiments is to surface and address gaps*), we **generalize the sharing-policy mechanism** to be
ontology-agnostic, migrate Experiments 1–2 (and the demo) onto it, and fix everything else in *our*
code that the change touches.

## Constraints (hard)

1. **The ant-rdf ontology and koi data are immutable givens.** We load them verbatim into Flexo and
   never edit ant-rdf or alter its triples. Sharing policies must be expressed entirely in terms of
   patterns **already present** in the data (existing `ant:` / `dcterms:` / `rdfs:` terms). It is more
   realistic to require sharing policies to respect existing data patterns than to reshape data for
   the policy.
2. **Ontology/data feedback is captured as findings, not edits.** Where the data's shape makes a
   desired projection awkward (e.g. analysis prose riding on the same `dcterms:description` predicate
   as structural description), we record it as an experiment finding.
3. **`multi-agent-dg/` is out of scope.** It is a separate git submodule with its own independent
   `discourse_graph` package; changing `flexo_poc` does not affect it.
4. **Backward compatibility.** Existing `flexo_poc` unit tests and Experiments 1–2 must still pass.

## Part A — Generalized sharing policy

### The model: a declarative projection spec

A sharing policy becomes a declarative projection over the source graph, with four fields, **all
referencing existing IRIs in the data** (nothing invented in the analysed data):

| Field | Meaning |
|---|---|
| `include_types` | Types whose instances are exported **in full** (all their properties), subject to edge-bounding. |
| `stub_types` *(new)* | Types whose instances are exported as **stubs only** — `rdf:type` + `rdfs:label`. Identity without payload/prose. |
| `edge_predicates` *(was hard-wired `DISCOURSE_PREDICATES`)* | Relational predicates subject to **edge-bounding**: a triple with such a predicate is exported only if its object is also a permitted node. |
| `exclude_nodes` | Explicit node IRIs never exported. |

**Permitted set** = instances of (`include_types` ∪ `stub_types`) − `exclude_nodes`.

**Export `CONSTRUCT` semantics:**
- For each permitted node of an `include_types` type: emit `(?n ?p ?o)`, where if `?p ∈ edge_predicates`
  and `?o` is not a literal, `?o` must also be permitted (edge-bounding, unchanged from Exp 1).
- For each permitted node of a `stub_types` type: emit only `(?n rdf:type ?t)` and `(?n rdfs:label ?l)`.

`stub_types` is the key addition. It expresses "share this entity's identity but not its prose/detail"
**without** any per-type predicate surgery — which keeps the policy honest about the data's existing
uniform use of `dcterms:description`.

### Named profiles

Profiles make the generalization legible; each experiment selects one:

- **`DISCOURSE_EVIDENCE_PROFILE`** — `include_types=[dg:Evidence]`, `stub_types=[]`,
  `edge_predicates=DISCOURSE_PREDICATES`, `exclude_nodes` supplied per call (e.g. `[E2]`).
  Reproduces Exp 1/2 behavior exactly.
- **`ANT_COMPARISON_PROFILE`** — `include_types=[ant:Characterization, ant:Network, ant:Translation,
  ant:Problematization, ant:Interessement, ant:Enrolment, ant:Mobilization, ant:Perspective]`,
  `stub_types=[ant:Actant, ant:Practice]`, `edge_predicates=[]`, `exclude_nodes=[]`.

Result for koi: networks, translations (+ the four Callon moments), characterizations (whole,
including their `dcterms:description` — see decision below), perspective metadata are shared;
**actants and practices are shared as stubs** (label + type only); **actant description prose is never
shared**. Uploads/field-notes/provenance are simply never loaded into the canonical graph, so they
cannot leak.

**Decision — keep characterizations whole.** The chosen projection withholds *actant* prose only.
Characterizations are exported whole (their structured fields `assignsRole` / `characterizes` /
`invarianceCriterion` / `perPractice` / `withinNetwork` are the comparison signal; their
`dcterms:description` rides along). Stripping characterization prose would require a type-scoped
predicate filter that fights the data's uniform `dcterms:description` pattern — explicitly out of
scope per Constraint 1, and recorded as a finding instead.

### API changes (within `flexo_poc`)

- [policy.py](../../../flexo_poc/policy.py):
  - Keep `DISCOURSE_PREDICATES` as the **default** for `edge_predicates` (back-compat).
  - Add `STUB`-aware logic to `build_edge_bounded_construct(...)`: new optional params
    `edge_predicates`, `stub_types` (defaults preserve current behavior).
  - `declare_sharing_policy(...)` and `get_policy(...)`: persist/read the new fields in the policy
    graph via new predicates `dg:edgePredicate`, `dg:stubType` (kept in `dg:` for continuity; a
    future `share:` namespace is noted as possible but not done now).
  - `export_policy(...)`: pass the new fields through to the builder.
  - Add the two profile constants.
- [orchestrator.py](../../../flexo_poc/orchestrator.py): `declare_policy(...)` gains optional
  `stub_types` / `edge_predicates` (defaulting to discourse), passed through to `declare_sharing_policy`.

### Migration of existing callers

- [scripts/demo.py](../../../scripts/demo.py), [experiments/01-…](../../../experiments/01-polycentric-sharing-demo/),
  [experiments/02-…](../../../experiments/02-hybrid-cloud-local-sharing/run_hybrid_demo.py): switch the
  `declare_policy` call to the generalized form selecting `DISCOURSE_EVIDENCE_PROFILE`, and re-run to
  prove green. (Behavior identical; the call now visibly conforms to the general pattern.)
- [flexo_poc/tests/test_policy.py](../../../flexo_poc/tests/test_policy.py),
  [test_policy_enforcement.py](../../../flexo_poc/tests/test_policy_enforcement.py): existing tests
  stay green (defaults preserved). **Add** tests for `stub_types` (only type+label emitted) and
  configurable `edge_predicates` (ANT-style projection), so the suite covers the generalization.
- [designs/](../../../designs/): update any doc describing the old policy API.
- `multi-agent-dg/`: untouched.

## Part B — Experiment 3: counterfactual collaborative build

### Topology

```
mzargham (LOCAL Flexo, Rosetta)            Ellie Rennie (REMOTE try-layer1)
canonical: architectural reading           canonical: ethnographic reading
        |  publish ANT_COMPARISON_PROFILE projection ──►  ingested-architectural (read-only)
  ingested-ethnographic (read-only) ◄── publish ANT_COMPARISON_PROFILE projection
        |                                            |
  compile comparison brief                    compile comparison brief
        └─────────── diff → equivalent ──────────────┘
```

### The seam: common referents, distinct readings (the heart of Exp 3)

The existing ant-rdf ontology already supports two readings sharing actant IRIs **without** collapsing
into one perspective. We must preserve this, not work around it:

- **Actants are perspective-agnostic common referents.** The same IRI (e.g.
  `…/cases/koi/actant/beneficiary-org-members`) is legitimately referenced by both readings. An actant
  IRI may appear in one reading, the other, or both — and appearing in both is *expected*, not a
  conflict.
- **The divergent readings live entirely in perspective-scoped entities**, never on the actant:
  each `ant:Characterization` carries `ant:assignsRole` + `ant:invarianceCriterion` + `ant:perPractice`
  + `ant:withinNetwork`; each reading has its own `ant:Network` / `ant:Translation` / `ant:Perspective`
  IRI (`…/architectural` vs `…/ethnographic`).
- **The comparison join is therefore:** `actant ←ant:characterizes← characterization →ant:withinNetwork→
  perspective-network`. Same actant IRI = shared ground; characterizations grouped by their network =
  the two readings kept apart. **No `owl:sameAs`, no alignment predicate, no new terms.**

Three commitments enforce non-collapse:

1. **IRIs verbatim.** Actant IRIs are loaded and projected unchanged across both instances — never
   per-instance namespaced. The common IRI *is* the join.
2. **Perspectives stay physically separate.** The peer's reading lands in a read-only `ingested-<peer>`
   branch. The merged comparison view is assembled **client-side as an rdflib `Dataset` with one named
   graph per source** (own canonical perspective; peer projection). The shared actant IRI coincides
   across the two named graphs (the seam); the perspectives never fuse, and the renderer can label
   "asserted here" vs "received from peer."
3. **No merged perspective is written back.** The comparison is a derived *view* (a Markdown brief),
   never a new canonical `ant:Perspective`. Both instances keep exactly their own one reading as
   canonical, forever.

### Counterfactual collaborative sequence (scripted as acts)

The run narrates a believable collaboration history, not a flat load-then-share:

- **Act 0 — Shared field site.** Both analysts work the same koi field site; actant referents live
  under the shared case namespace `…/cases/koi/actant/*`. (Reflected by loading data that already
  shares IRIs; narrated explicitly so the seam is visible.)
- **Act 1 — mzargham authors the architectural reading** on his LOCAL instance: load the architectural
  perspective (perspective, network, translation, 4 moments, actants, characterizations) + referenced
  shared practices, onto canonical `master`. Verbatim from ant-rdf; no edits.
- **Act 2 — Ellie authors the ethnographic reading** on the REMOTE try-layer1 instance: load the
  ethnographic perspective the same way, onto its canonical `master`.
- **Act 3 — Mutual permissioning.** Each declares an `ANT_COMPARISON_PROFILE` sharing policy granting
  the *other* agent the comparison projection of their reading (the explicit "we permissioned each
  other"). Neither grants full instance access.
- **Act 4 — Bidirectional publish.** mzargham exports the architectural projection → ingested into
  Ellie's remote `ingested-architectural` (read-only, provenance-tagged); Ellie exports the
  ethnographic projection → ingested into mzargham's local `ingested-ethnographic`. Actant stubs carry
  the **common IRIs**, so they land *on top of* the existing referents without forking them.
- **Act 5 — Independent comparative analysis.** Each side builds a `Dataset` (own canonical perspective
  graph + ingested peer projection graph) and renders a `koi-comparison`-style brief: actant pivot
  (role per perspective → **converge / diverge / single-frame**, grouped by `withinNetwork`) + networks
  side-by-side + translations side-by-side. Self-contained (rdflib/SPARQL in the experiment; no
  dependency on ant-rdf's compiler).
- **Act 6 — Equivalence + non-collapse checks.** Diff the two briefs for semantic equivalence; assert
  the readings did not collapse (see criteria below).

### "Not full access" enforced two ways
- Only the projection leaves each instance (actant/practice stubs; no actant prose; no uploads/notes).
- The peer's copy is a **read-only, provenance-tagged `ingested-*` branch**; neither party can query
  the other's full instance.

### Verification / success criteria
- Full `flexo_poc` unit suite green; Exp 1 & 2 re-run green on the generalized API.
- Both projections ingest without error.
- **Redaction check:** no `ant:Actant` `dcterms:description` triple appears in either `ingested-*`
  branch (actants arrived as stubs).
- **Seam / non-collapse checks** (the core of Exp 3):
  - At least one shared actant IRI (e.g. `…/actant/beneficiary-org-members`) carries characterizations
    from **both** perspectives in the merged view, distinguishable by `ant:withinNetwork`
    (`…/network/architectural` vs `…/network/ethnographic`).
  - The merged view contains exactly **two** `ant:Perspective` entities and **two** `ant:Network`
    entities — the readings stayed distinct; **no** third/merged perspective or network exists.
  - No actant IRI has had its identity forked/renamed per instance (same IRIs on both sides).
  - Neither Flexo instance has had a merged perspective written back: each instance's canonical
    `master` still holds exactly its own one reading (1 perspective).
- **Findings reproduced:** divergence on `integration-teams` (Intermediary↔Mediator) and
  `beneficiary-org-members` (Intermediary↔Mediator); convergence on `research-collaborators`
  (Mediator both); single-frame actants listed per side.
- The two briefs are equivalent.

### Deliverables
```
experiments/03-koi-two-readings-collaboration/
├── README.md                              reproducibility guide + findings (incl. ontology feedback)
├── run_koi_collaboration.py               experiment driver
├── comparison-local-mzargham-20260602.md  brief compiled on local side
├── comparison-remote-erennie-20260602.md  brief compiled on remote side
└── run-output-20260602.log
```
plus a new row + finding in [experiments/README.md](../../../experiments/README.md).

## Risks / open items
- **Latency** on the hosted service for the heavier ANT load/CONSTRUCT; mitigated by `FLEXO_HTTP_TIMEOUT`.
- **Practice labels:** stub projection of `ant:Practice` needs `rdfs:label`; if absent in shared data,
  stub is type-only (recorded as finding, not fixed).
- **Policy vocabulary** stays in `dg:`; a neutral `share:` namespace is a future cleanup, not now.
- **Comparison fidelity:** the self-contained renderer reproduces koi-comparison's *substance*
  (convergence/divergence/single-frame + networks/translations), not byte-identical ant-rdf output.

## Findings to capture during the experiment (ontology/data feedback)
- Analysis prose and structural description share one predicate (`dcterms:description`) across
  actants, characterizations, networks — so a "share structure, not prose" policy cannot redact at
  predicate granularity without type scoping. Stub-by-type is the pragmatic workaround; a data-side
  convention (distinct predicate for analyst prose) would let policies redact more precisely.
- Whether sharing identity-stubs of single-frame actants (present in only one reading) is desirable,
  or whether the projection should also stub the *unreferenced* actants — a policy-granularity vs
  comparison-completeness tradeoff.
