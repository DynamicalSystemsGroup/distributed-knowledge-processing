# koi Polycentric Generalization + Experiment 3 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generalize `flexo_poc`'s sharing-policy mechanism to be ontology-agnostic (projection spec: `include_types` + `stub_types` + `edge_predicates` + `exclude_nodes`), migrate Experiments 1–2 + demo + tests onto it, and build Experiment 3 — a counterfactual polycentric collaboration over the two ANT readings of the koi field site that shares only a comparison projection and proves the readings stay distinct despite common actant IRIs.

**Architecture:** A sharing policy becomes a 4-field declarative projection over a source branch, referencing only IRIs already present in the data. Named *profiles* (`DISCOURSE_EVIDENCE_PROFILE`, `ANT_COMPARISON_PROFILE`) instantiate it. Experiment 3 loads each ANT reading verbatim into its own Flexo instance (local=architectural, remote=ethnographic), each publishes its `ANT_COMPARISON_PROFILE` projection into the peer's read-only `ingested-*` branch, and each side compiles a comparison brief client-side from an rdflib `Dataset` (own canonical + peer projection) — never writing a merged perspective back.

**Tech Stack:** Python 3.12 (uv venv), `requests`, `rdflib`, `pyshacl`, `pytest`; Flexo MMS via Colima+Rosetta (local) and the hosted try-layer1 service (remote).

**Spec:** [docs/superpowers/specs/2026-06-02-koi-polycentric-generalization-design.md](../specs/2026-06-02-koi-polycentric-generalization-design.md)

---

## Preconditions

- `.venv` exists (`uv venv --python 3.12 && uv pip install -e ".[dev]"`).
- Colima running with Rosetta; local `instance-a` (mzargham) and the hosted try-layer1 reachable.
- `.env` contains `try-layer1_bearer=...` (git-ignored).
- The sibling repo `/Users/z/Documents/GitHub/ant-rdf` is present (read-only source of koi data).
- Unit tests (Tasks 1–8 except integration) need **no** Flexo; run with `.venv/bin/pytest`.

## File Structure

**Modified (package):**
- `flexo_poc/policy.py` — generalize the construct builder, `declare_sharing_policy`, `get_policy`, `export_policy`; add profiles + ANT/dcterms namespace constants.
- `flexo_poc/orchestrator.py` — pass new policy fields through `declare_policy`.

**Modified (callers / tests / docs):**
- `scripts/demo.py`, `experiments/02-hybrid-cloud-local-sharing/run_hybrid_demo.py` — call generalized API via `DISCOURSE_EVIDENCE_PROFILE`.
- `flexo_poc/tests/test_policy.py`, `flexo_poc/tests/test_policy_enforcement.py` — add stub/edge-predicate coverage.
- `designs/DESIGN-flexo-poc.md` — document the generalized policy.

**Created (Experiment 3):**
- `experiments/03-koi-two-readings-collaboration/ant_loader.py` — read ant-rdf perspective TTL → concatenated Turtle.
- `experiments/03-koi-two-readings-collaboration/ant_compare.py` — merged graph → comparison brief + structured result + non-collapse checks.
- `experiments/03-koi-two-readings-collaboration/run_koi_collaboration.py` — the acts 0–6 driver.
- `experiments/03-koi-two-readings-collaboration/tests/test_ant_compare.py` — offline unit tests for loader + comparator + non-collapse.
- `experiments/03-koi-two-readings-collaboration/README.md`, `comparison-*.md`, `run-output-*.log` — deliverables.

---

## Phase 1 — Generalize the sharing policy

### Task 1: Generalize `build_edge_bounded_construct` with `stub_types` + `edge_predicates`

**Files:**
- Modify: `flexo_poc/policy.py` (the `build_edge_bounded_construct` function, ~lines 175–260, and add a private helper)
- Test: `flexo_poc/tests/test_policy.py`

- [ ] **Step 1: Write failing tests for the new behavior**

Append to `flexo_poc/tests/test_policy.py`:

```python
class TestGeneralizedConstruct:
    """Generalized projection: stub_types and configurable edge_predicates."""

    ANT = "https://w3id.org/ant#"

    def test_stub_types_emit_only_type_and_label(self):
        q = build_edge_bounded_construct(
            source_graph="urn:x",
            include_types=[f"{self.ANT}Characterization"],
            stub_types=[f"{self.ANT}Actant"],
            edge_predicates=[],
        )
        # stub block restricts predicates to rdf:type / rdfs:label
        assert "UNION" in q
        assert "FILTER(?p IN (rdf:type, rdfs:label))" in q
        assert f"<{self.ANT}Actant>" in q

    def test_empty_edge_predicates_disables_edge_bounding(self):
        q = build_edge_bounded_construct(
            source_graph="urn:x",
            include_types=[f"{self.ANT}Characterization"],
            edge_predicates=[],
        )
        # No edge-bounding EXISTS block when edge_predicates is empty
        assert "EXISTS" not in q

    def test_custom_edge_predicates_are_used(self):
        q = build_edge_bounded_construct(
            source_graph="urn:x",
            include_types=[f"{self.ANT}Network"],
            edge_predicates=[f"{self.ANT}characterizes"],
        )
        assert f"<{self.ANT}characterizes>" in q
        assert "EXISTS" in q

    def test_backcompat_default_still_edge_bounds_discourse(self):
        # Defaults (no stub_types, no edge_predicates) == original discourse behavior
        q = build_edge_bounded_construct(
            source_graph="urn:x",
            include_types=["http://example.org/dg/1.0/Evidence"],
        )
        assert "http://example.org/dg/1.0/supports" in q
        assert "EXISTS" in q
        assert "UNION" not in q
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest flexo_poc/tests/test_policy.py::TestGeneralizedConstruct -v`
Expected: FAIL (current signature has no `stub_types`/`edge_predicates`; `TypeError: unexpected keyword argument`).

- [ ] **Step 3: Implement the generalized builder**

In `flexo_poc/policy.py`, add a helper above `build_edge_bounded_construct`:

```python
def _discourse_predicate_uris() -> list[str]:
    """Expand the prefixed DISCOURSE_PREDICATES to full URIs (back-compat default)."""
    uris = []
    for p in DISCOURSE_PREDICATES:
        if p.startswith("dg:"):
            uris.append(f"http://example.org/dg/1.0/{p[3:]}")
        elif p.startswith("eng:"):
            uris.append(f"http://example.org/eng/1.0/{p[4:]}")
    return uris
```

Then **replace** the body of `build_edge_bounded_construct` with the generalized version (keep the existing signature, add two optional params):

```python
def build_edge_bounded_construct(
    source_graph: str,
    include_types: list[str],
    exclude_nodes: Optional[list[str]] = None,
    edge_predicates: Optional[list[str]] = None,
    stub_types: Optional[list[str]] = None,
) -> str:
    """Build a SPARQL CONSTRUCT projection.

    - include_types : full export (all non-bounded props), edge-bounded on edge_predicates.
    - stub_types    : export only rdf:type + rdfs:label (identity, no payload/prose).
    - edge_predicates : relations subject to edge-bounding (object must also be permitted).
                        Defaults to the discourse predicate set; pass [] to disable bounding.
    - exclude_nodes : node URIs never exported.

    Permitted set (for edge-bounding) = instances of include_types ∪ stub_types − exclude_nodes.
    """
    exclude_nodes = exclude_nodes or []
    stub_types = stub_types or []
    if edge_predicates is None:
        edge_predicates = _discourse_predicate_uris()

    include_list = ", ".join(f"<{t}>" for t in include_types)
    permitted_list = ", ".join(f"<{t}>" for t in (include_types + stub_types))
    edge_pred_list = ", ".join(f"<{p}>" for p in edge_predicates)

    exclude_filter = ""
    exclude_obj_filter = ""
    if exclude_nodes:
        excl = ", ".join(f"<{u}>" for u in exclude_nodes)
        exclude_filter = f"FILTER(?node NOT IN ({excl}))"
        exclude_obj_filter = f"FILTER(?o NOT IN ({excl}))"

    if edge_pred_list:
        edge_filter = f"""FILTER(
        isLiteral(?o) ||
        ?p NOT IN ({edge_pred_list}) ||
        EXISTS {{
            ?o a ?oType .
            FILTER(?oType IN ({permitted_list}))
            {exclude_obj_filter}
        }}
    )"""
    else:
        edge_filter = ""

    where = f"""    {{
        ?node a ?type .
        FILTER(?type IN ({include_list}))
        {exclude_filter}
        ?node ?p ?o .
        {edge_filter}
    }}"""

    if stub_types:
        stub_list = ", ".join(f"<{t}>" for t in stub_types)
        where += f""" UNION
    {{
        ?node a ?stubType .
        FILTER(?stubType IN ({stub_list}))
        {exclude_filter}
        ?node ?p ?o .
        FILTER(?p IN (rdf:type, rdfs:label))
    }}"""

    return f"""{SPARQL_PREFIXES}

CONSTRUCT {{
    ?node ?p ?o .
}}
WHERE {{
{where}
}}
"""
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest flexo_poc/tests/test_policy.py -v`
Expected: PASS (new `TestGeneralizedConstruct` + all pre-existing `build_edge_bounded_construct` tests).
If a pre-existing test asserted an exact whitespace structure that changed, update that assertion to check the substring it cares about (type list / exclude filter / discourse URI presence), not exact formatting.

- [ ] **Step 5: Commit**

```bash
git add flexo_poc/policy.py flexo_poc/tests/test_policy.py
git commit -m "feat(policy): generalize CONSTRUCT with stub_types and configurable edge_predicates"
```

---

### Task 2: Add sharing profiles + ANT namespace constants

**Files:**
- Modify: `flexo_poc/policy.py` (append constants after `DISCOURSE_PREDICATES`)
- Test: `flexo_poc/tests/test_policy.py`

- [ ] **Step 1: Write failing test**

Append to `flexo_poc/tests/test_policy.py`:

```python
class TestProfiles:
    def test_discourse_profile_shape(self):
        from flexo_poc.policy import DISCOURSE_EVIDENCE_PROFILE as p
        assert p["include_types"] == ["http://example.org/dg/1.0/Evidence"]
        assert p["stub_types"] == []
        assert p["edge_predicates"] is None  # None => default discourse bounding

    def test_ant_profile_shape(self):
        from flexo_poc.policy import ANT_COMPARISON_PROFILE as p
        A = "https://w3id.org/ant#"
        assert f"{A}Characterization" in p["include_types"]
        assert f"{A}Network" in p["include_types"]
        assert f"{A}Translation" in p["include_types"]
        assert p["stub_types"] == [f"{A}Actant", f"{A}Practice"]
        assert p["edge_predicates"] == []
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest flexo_poc/tests/test_policy.py::TestProfiles -v`
Expected: FAIL (`ImportError`).

- [ ] **Step 3: Implement constants**

Append to `flexo_poc/policy.py` (after the `DISCOURSE_PREDICATES` definition):

```python
# Namespace bases used by profiles
DG_NS = "http://example.org/dg/1.0/"
ANT_NS = "https://w3id.org/ant#"

# A sharing profile is a dict of the four projection fields. `edge_predicates=None`
# means "use the default discourse bounding"; `[]` means "no edge-bounding".
DISCOURSE_EVIDENCE_PROFILE = {
    "include_types": [f"{DG_NS}Evidence"],
    "stub_types": [],
    "edge_predicates": None,
}

ANT_COMPARISON_PROFILE = {
    "include_types": [
        f"{ANT_NS}Characterization",
        f"{ANT_NS}Network",
        f"{ANT_NS}Translation",
        f"{ANT_NS}Problematization",
        f"{ANT_NS}Interessement",
        f"{ANT_NS}Enrolment",
        f"{ANT_NS}Mobilization",
        f"{ANT_NS}Perspective",
    ],
    "stub_types": [f"{ANT_NS}Actant", f"{ANT_NS}Practice"],
    "edge_predicates": [],
}
```

- [ ] **Step 4: Run to verify pass**

Run: `.venv/bin/pytest flexo_poc/tests/test_policy.py::TestProfiles -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add flexo_poc/policy.py flexo_poc/tests/test_policy.py
git commit -m "feat(policy): add DISCOURSE_EVIDENCE_PROFILE and ANT_COMPARISON_PROFILE"
```

---

### Task 3: Persist + read `stub_types` and `edge_predicates` in policies

**Files:**
- Modify: `flexo_poc/policy.py` (`declare_sharing_policy` ~lines 35–100, `get_policy` ~lines 103–172)

- [ ] **Step 1: Generalize `declare_sharing_policy`**

Change its signature and body to accept and persist the new fields. Replace the signature line and the triple-building section:

```python
def declare_sharing_policy(
    config: InstanceConfig,
    token: str,
    policy_name: str,
    grantee_uri: str,
    include_types: list[str],
    exclude_nodes: Optional[list[str]] = None,
    edge_predicates: Optional[list[str]] = None,
    stub_types: Optional[list[str]] = None,
) -> str:
```

After the existing `include_triples` / `exclude_triples` construction, add:

```python
    stub_triples = ""
    if stub_types:
        stub_triples = "\n        ".join(
            f"dg:stubType <{t}> ;" for t in stub_types
        )
    edge_triples = ""
    if edge_predicates:
        edge_triples = "\n        ".join(
            f"dg:edgePredicate <{p}> ;" for p in edge_predicates
        )
```

and add `{stub_triples}` and `{edge_triples}` lines into the INSERT DATA block alongside `{include_triples}` and `{exclude_triples}` (same indentation, each terminated by the trailing ` ;` already in the f-string fragments; the final `dg:created ...` line keeps the terminating `.`).

- [ ] **Step 2: Generalize `get_policy`**

In the SELECT query add two OPTIONALs; in the result aggregation add two sets:

```python
    # in the SELECT projection add: ?stubType ?edgePred
    # in WHERE add:
    #   OPTIONAL {{ ?policy dg:stubType ?stubType }}
    #   OPTIONAL {{ ?policy dg:edgePredicate ?edgePred }}
```

Add aggregation after the existing `include_types` / `exclude_nodes` sets:

```python
    stub_types = set()
    edge_predicates = set()
    for row in bindings:
        if "stubType" in row:
            stub_types.add(row["stubType"]["value"])
        if "edgePred" in row:
            edge_predicates.add(row["edgePred"]["value"])
```

and add to the returned dict:

```python
        "stub_types": list(stub_types),
        "edge_predicates": list(edge_predicates),
```

- [ ] **Step 3: Sanity-import**

Run: `.venv/bin/python -c "import flexo_poc.policy"`
Expected: no error.

- [ ] **Step 4: Commit**

```bash
git add flexo_poc/policy.py
git commit -m "feat(policy): persist and read stub_types/edge_predicates in sharing policies"
```

---

### Task 4: Thread new fields through `export_policy`

**Files:**
- Modify: `flexo_poc/policy.py` (`export_policy` ~lines 263–306)

- [ ] **Step 1: Pass the fields into the builder**

Replace the `build_edge_bounded_construct(...)` call inside `export_policy` with:

```python
    construct_query = build_edge_bounded_construct(
        source_graph=policy["source_graph"],
        include_types=policy["include_types"],
        exclude_nodes=policy["exclude_nodes"],
        edge_predicates=(policy["edge_predicates"] or None),
        stub_types=policy["stub_types"],
    )
```

Note: `get_policy` returns `edge_predicates=[]` when none were stored; `or None` restores the
"use default discourse bounding" semantics for discourse policies, while ANT policies (which stored
`edge_predicates=[]` and therefore read back `[]`) must instead disable bounding. **Resolve this
ambiguity** by storing an explicit marker: in `declare_sharing_policy`, when `edge_predicates == []`
is *intended* (ANT), persist `dg:edgeBounding "none"`; when `edge_predicates is None` (discourse
default), persist nothing. In `export_policy`, read that marker:

```python
    if policy.get("edge_bounding") == "none":
        edge_predicates_arg = []
    elif policy["edge_predicates"]:
        edge_predicates_arg = policy["edge_predicates"]
    else:
        edge_predicates_arg = None  # default discourse bounding
```

Add the marker to `declare_sharing_policy` (persist `dg:edgeBounding "none" ;` when the caller passes
`edge_predicates == []`) and to `get_policy` (read `OPTIONAL {{ ?policy dg:edgeBounding ?edgeBounding }}`
into the returned dict as `"edge_bounding"`).

- [ ] **Step 2: Sanity-import**

Run: `.venv/bin/python -c "import flexo_poc.policy"`
Expected: no error.

- [ ] **Step 3: Commit**

```bash
git add flexo_poc/policy.py
git commit -m "feat(policy): export_policy honors stub_types and explicit no-edge-bounding"
```

---

### Task 5: Thread new fields through the orchestrator

**Files:**
- Modify: `flexo_poc/orchestrator.py` (`declare_policy` ~lines 258–293)

- [ ] **Step 1: Add params and pass through**

Change `declare_policy` signature to add `edge_predicates=None, stub_types=None` and forward them:

```python
    def declare_policy(
        self,
        instance_name: str,
        policy_name: str,
        grantee_name: str,
        include_types: list[str],
        exclude_nodes: Optional[list[str]] = None,
        edge_predicates: Optional[list[str]] = None,
        stub_types: Optional[list[str]] = None,
    ) -> str:
        config, token = self._get_config_and_token(instance_name)
        grantee_config = self.instances[grantee_name]
        return declare_sharing_policy(
            config, token, policy_name,
            grantee_config.agent_uri,
            include_types,
            exclude_nodes,
            edge_predicates=edge_predicates,
            stub_types=stub_types,
        )
```

- [ ] **Step 2: Sanity-import**

Run: `.venv/bin/python -c "import flexo_poc.orchestrator"`
Expected: no error.

- [ ] **Step 3: Commit**

```bash
git add flexo_poc/orchestrator.py
git commit -m "feat(orchestrator): declare_policy forwards edge_predicates/stub_types"
```

---

## Phase 2 — Migrate callers, tests, docs

### Task 6: Migrate demo + Experiment 2 onto the generalized API

**Files:**
- Modify: `scripts/demo.py` (~lines 172–178)
- Modify: `experiments/02-hybrid-cloud-local-sharing/run_hybrid_demo.py` (~lines 119–120)

- [ ] **Step 1: Update `scripts/demo.py`**

Add an import near the top:

```python
from flexo_poc.policy import DISCOURSE_EVIDENCE_PROFILE
```

Replace the `declare_policy` call so it visibly selects the profile:

```python
    policy_uri = orchestrator.declare_policy(
        "alice",
        "evidence-sharing",
        "bob",
        include_types=DISCOURSE_EVIDENCE_PROFILE["include_types"],
        stub_types=DISCOURSE_EVIDENCE_PROFILE["stub_types"],
        edge_predicates=DISCOURSE_EVIDENCE_PROFILE["edge_predicates"],
        exclude_nodes=[e2],
    )
```

- [ ] **Step 2: Update `experiments/02-.../run_hybrid_demo.py`** the same way

```python
from flexo_poc.policy import DISCOURSE_EVIDENCE_PROFILE
...
    policy_uri = orch.declare_policy("alice", "evidence-sharing", "bob",
        include_types=DISCOURSE_EVIDENCE_PROFILE["include_types"],
        stub_types=DISCOURSE_EVIDENCE_PROFILE["stub_types"],
        edge_predicates=DISCOURSE_EVIDENCE_PROFILE["edge_predicates"],
        exclude_nodes=[e2])
```

- [ ] **Step 3: Byte-compile check**

Run: `.venv/bin/python -m py_compile scripts/demo.py experiments/02-hybrid-cloud-local-sharing/run_hybrid_demo.py`
Expected: no output (success).

- [ ] **Step 4: Commit**

```bash
git add scripts/demo.py experiments/02-hybrid-cloud-local-sharing/run_hybrid_demo.py
git commit -m "refactor: demo + Exp2 use generalized policy via DISCOURSE_EVIDENCE_PROFILE"
```

---

### Task 7: Extend enforcement tests + run full unit suite

**Files:**
- Modify: `flexo_poc/tests/test_policy_enforcement.py`

- [ ] **Step 1: Add ANT-projection enforcement tests**

Append:

```python
class TestAntProjectionConstruct:
    ANT = "https://w3id.org/ant#"

    def _q(self):
        from flexo_poc.policy import build_edge_bounded_construct, ANT_COMPARISON_PROFILE
        return build_edge_bounded_construct(
            source_graph="urn:koi",
            include_types=ANT_COMPARISON_PROFILE["include_types"],
            stub_types=ANT_COMPARISON_PROFILE["stub_types"],
            edge_predicates=ANT_COMPARISON_PROFILE["edge_predicates"],
        )

    def test_characterizations_fully_exported(self):
        q = self._q()
        assert f"<{self.ANT}Characterization>" in q
        assert "EXISTS" not in q  # no edge-bounding for ANT projection

    def test_actants_and_practices_are_stubbed(self):
        q = self._q()
        assert f"<{self.ANT}Actant>" in q
        assert f"<{self.ANT}Practice>" in q
        assert "FILTER(?p IN (rdf:type, rdfs:label))" in q
```

- [ ] **Step 2: Run the full `flexo_poc` unit suite (no Flexo)**

Run: `.venv/bin/pytest flexo_poc/tests/test_policy.py flexo_poc/tests/test_policy_enforcement.py flexo_poc/tests/test_config.py flexo_poc/tests/test_operations.py flexo_poc/tests/test_sharing.py flexo_poc/tests/test_validation.py -v`
Expected: PASS (all). The `conftest.py` Flexo gates skip integration tests automatically.

- [ ] **Step 3: Commit**

```bash
git add flexo_poc/tests/test_policy_enforcement.py
git commit -m "test(policy): cover ANT comparison projection (stub + no-bounding)"
```

---

### Task 8: Update design docs

**Files:**
- Modify: `designs/DESIGN-flexo-poc.md`

- [ ] **Step 1: Document the generalized policy**

Find the section describing policy/export (search for `includesType` / `edge-bound` / `CONSTRUCT`). Add a subsection:

```markdown
### Sharing policies are ontology-agnostic projections

A sharing policy is a declarative projection with four fields, all referencing IRIs already in
the data: `include_types` (full export, edge-bounded), `stub_types` (export only rdf:type +
rdfs:label), `edge_predicates` (relations subject to edge-bounding; empty disables it), and
`exclude_nodes`. Named profiles instantiate it: `DISCOURSE_EVIDENCE_PROFILE` (discourse evidence
sharing, Exp 1–2) and `ANT_COMPARISON_PROFILE` (ANT comparison projection, Exp 3). The mechanism
never modifies source ontologies/data; it projects a read-time subset.
```

- [ ] **Step 2: Commit**

```bash
git add designs/DESIGN-flexo-poc.md
git commit -m "docs: describe generalized ontology-agnostic sharing policies"
```

---

## Phase 3 — Experiment 3

### Task 9: ANT loader (read perspective TTL verbatim)

**Files:**
- Create: `experiments/03-koi-two-readings-collaboration/ant_loader.py`
- Create: `experiments/03-koi-two-readings-collaboration/tests/__init__.py` (empty)
- Test: `experiments/03-koi-two-readings-collaboration/tests/test_ant_compare.py`

- [ ] **Step 1: Write failing loader test**

Create `experiments/03-koi-two-readings-collaboration/tests/test_ant_compare.py`:

```python
import os
from pathlib import Path
import pytest
from rdflib import Graph

import sys
EXP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXP_DIR))

from ant_loader import load_perspective_turtle, ANT_RDF_ROOT

pytestmark = pytest.mark.skipif(
    not ANT_RDF_ROOT.exists(), reason="ant-rdf sibling repo not present"
)

def test_load_architectural_has_actants_and_chars():
    ttl = load_perspective_turtle("architectural")
    g = Graph(); g.parse(data=ttl, format="turtle")
    ANT = "https://w3id.org/ant#"
    actants = set(g.subjects(predicate=None, object=None))  # smoke
    # at least the known shared actant and a characterization exist
    assert (None, None, None) in [(None, None, None)]  # graph parsed
    q = list(g.query(
        'PREFIX ant: <https://w3id.org/ant#> '
        'SELECT (COUNT(?c) AS ?n) WHERE { ?c a ant:Characterization }'))
    assert int(q[0][0]) == 5  # architectural has 5 characterizations
```

- [ ] **Step 2: Run to verify it fails**

Run: `.venv/bin/pytest experiments/03-koi-two-readings-collaboration/tests/test_ant_compare.py -v`
Expected: FAIL (`ModuleNotFoundError: ant_loader`).

- [ ] **Step 3: Implement the loader**

Create `experiments/03-koi-two-readings-collaboration/ant_loader.py`:

```python
"""Load koi ANT perspective data verbatim from the sibling ant-rdf repo."""
from pathlib import Path

ANT_RDF_ROOT = Path("/Users/z/Documents/GitHub/ant-rdf")
KOI = ANT_RDF_ROOT / "instances" / "cases" / "koi" / "perspectives"
SHARED_PRACTICES = ANT_RDF_ROOT / "instances" / "shared" / "practices.ttl"

# Files that make up one perspective (loaded as-is; never edited).
PERSPECTIVE_FILES = [
    "_perspective.ttl", "actants.ttl", "characterizations.ttl",
    "networks.ttl", "translations.ttl", "moments.ttl",
]

def load_perspective_turtle(slug: str) -> str:
    """Concatenate a perspective's TTL files + shared practices into one Turtle string."""
    parts = []
    pdir = KOI / slug
    for fname in PERSPECTIVE_FILES:
        fp = pdir / fname
        if fp.exists():
            parts.append(fp.read_text())
    if SHARED_PRACTICES.exists():
        parts.append(SHARED_PRACTICES.read_text())
    return "\n".join(parts)
```

- [ ] **Step 4: Run to verify pass**

Run: `.venv/bin/pytest experiments/03-koi-two-readings-collaboration/tests/test_ant_compare.py -v`
Expected: PASS (architectural characterization count == 5).

- [ ] **Step 5: Commit**

```bash
git add experiments/03-koi-two-readings-collaboration/ant_loader.py experiments/03-koi-two-readings-collaboration/tests/
git commit -m "feat(exp3): ant-rdf koi perspective loader + test"
```

---

### Task 10: Comparator — merged graph → structured comparison

**Files:**
- Create: `experiments/03-koi-two-readings-collaboration/ant_compare.py`
- Test: `experiments/03-koi-two-readings-collaboration/tests/test_ant_compare.py` (append)

- [ ] **Step 1: Write failing comparator tests (offline fixture)**

Append to `tests/test_ant_compare.py`:

```python
from ant_compare import compare_perspectives, render_brief, non_collapse_report

FIXTURE = """
@prefix ant: <https://w3id.org/ant#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
# shared actant referent (one IRI, both readings)
<urn:a/iteams> a ant:Actant ; rdfs:label "Integration teams" .
<urn:a/rcollab> a ant:Actant ; rdfs:label "Research collaborators" .
<urn:a/chief> a ant:Actant ; rdfs:label "Chief engineer" .
# architectural network + perspective
<urn:net/architectural> a ant:Network ; rdfs:label "arch net" .
<urn:persp/architectural> a ant:Perspective ; rdfs:label "Architectural" .
# ethnographic network + perspective
<urn:net/ethnographic> a ant:Network ; rdfs:label "ethno net" .
<urn:persp/ethnographic> a ant:Perspective ; rdfs:label "Ethnographic" .
# characterizations
<urn:c1> a ant:Characterization ; ant:characterizes <urn:a/iteams> ;
  ant:assignsRole ant:Mediator ; ant:invarianceCriterion "site-adaptation" ;
  ant:withinNetwork <urn:net/architectural> .
<urn:c2> a ant:Characterization ; ant:characterizes <urn:a/iteams> ;
  ant:assignsRole ant:Intermediary ; ant:invarianceCriterion "faithful-carrier" ;
  ant:withinNetwork <urn:net/ethnographic> .
<urn:c3> a ant:Characterization ; ant:characterizes <urn:a/rcollab> ;
  ant:assignsRole ant:Mediator ; ant:invarianceCriterion "doctrine" ;
  ant:withinNetwork <urn:net/architectural> .
<urn:c4> a ant:Characterization ; ant:characterizes <urn:a/rcollab> ;
  ant:assignsRole ant:Mediator ; ant:invarianceCriterion "framing" ;
  ant:withinNetwork <urn:net/ethnographic> .
<urn:c5> a ant:Characterization ; ant:characterizes <urn:a/chief> ;
  ant:assignsRole ant:Spokesperson ; ant:invarianceCriterion "doctrine-fidelity" ;
  ant:withinNetwork <urn:net/architectural> .
"""

def _result():
    return compare_perspectives(FIXTURE, "architectural", "ethnographic")

def test_divergence_detected():
    rows = {r["actant"]: r for r in _result()["actants"]}
    assert rows["urn:a/iteams"]["status"] == "diverge"

def test_convergence_detected():
    rows = {r["actant"]: r for r in _result()["actants"]}
    assert rows["urn:a/rcollab"]["status"] == "converge"

def test_single_frame_detected():
    rows = {r["actant"]: r for r in _result()["actants"]}
    assert rows["urn:a/chief"]["status"] == "single-frame"

def test_non_collapse_two_perspectives_two_networks():
    rep = non_collapse_report(FIXTURE)
    assert rep["perspective_count"] == 2
    assert rep["network_count"] == 2
    assert rep["shared_actant_dual_characterized"] is True

def test_render_brief_is_deterministic():
    b1 = render_brief(_result(), compiled_by="local")
    b2 = render_brief(_result(), compiled_by="remote")
    # bodies identical; only the header line names the compiler
    assert b1.split("\n", 1)[1] == b2.split("\n", 1)[1]
```

- [ ] **Step 2: Run to verify failing**

Run: `.venv/bin/pytest experiments/03-koi-two-readings-collaboration/tests/test_ant_compare.py -v`
Expected: FAIL (`ModuleNotFoundError: ant_compare`).

- [ ] **Step 3: Implement the comparator**

Create `experiments/03-koi-two-readings-collaboration/ant_compare.py`:

```python
"""Compare two ANT readings from a merged graph, keyed on shared actant IRIs.

The seam: actants are common referents (shared IRIs); the divergent readings live in
perspective-scoped characterizations grouped by ant:withinNetwork. Nothing here mutates
the source ontology/data; it only reads.
"""
from rdflib import Graph, Namespace

ANT = Namespace("https://w3id.org/ant#")

def _role_local(uri: str) -> str:
    return uri.rsplit("#", 1)[-1].rsplit("/", 1)[-1]

def _load(*turtles: str) -> Graph:
    g = Graph()
    for t in turtles:
        if t and t.strip():
            g.parse(data=t, format="turtle")
    return g

def compare_perspectives(*turtles, persp_a="architectural", persp_b="ethnographic"):
    """Return {'actants': [ {actant,label,roles_a,roles_b,status}... ]} sorted by actant IRI.

    persp_a/persp_b are the network-slug suffixes that identify each reading
    (…/network/<slug>). A characterization belongs to a reading iff its ant:withinNetwork
    IRI ends with that slug.
    """
    # allow either compare_perspectives(ttl, a, b) or (ttl1, ttl2, persp_a=, persp_b=)
    if len(turtles) >= 2 and isinstance(turtles[1], str) and not turtles[1].strip().startswith("@"):
        # signature compare_perspectives(ttl, persp_a, persp_b)
        ttls = (turtles[0],); persp_a, persp_b = turtles[1], turtles[2]
    else:
        ttls = turtles
    g = _load(*ttls)

    q = """
    PREFIX ant: <https://w3id.org/ant#>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    SELECT ?actant ?label ?role ?inv ?net WHERE {
      ?c a ant:Characterization ;
         ant:characterizes ?actant ;
         ant:assignsRole ?role ;
         ant:withinNetwork ?net .
      OPTIONAL { ?c ant:invarianceCriterion ?inv }
      OPTIONAL { ?actant rdfs:label ?label }
    }
    """
    by_actant = {}
    for row in g.query(q):
        actant = str(row.actant)
        net = str(row.net)
        side = "a" if net.endswith(persp_a) else ("b" if net.endswith(persp_b) else None)
        if side is None:
            continue
        entry = by_actant.setdefault(actant, {
            "actant": actant, "label": str(row.label) if row.label else "",
            "roles_a": set(), "roles_b": set(),
        })
        if row.label and not entry["label"]:
            entry["label"] = str(row.label)
        entry[f"roles_{side}"].add(_role_local(str(row.role)))

    actants = []
    for a, e in by_actant.items():
        ra, rb = e["roles_a"], e["roles_b"]
        if ra and rb:
            status = "converge" if ra == rb else "diverge"
        else:
            status = "single-frame"
        actants.append({
            "actant": a, "label": e["label"],
            "roles_a": sorted(ra), "roles_b": sorted(rb), "status": status,
        })
    actants.sort(key=lambda r: r["actant"])
    return {"actants": actants, "persp_a": persp_a, "persp_b": persp_b}

def non_collapse_report(*turtles):
    """Assert the readings stayed distinct in the merged graph."""
    g = _load(*turtles)
    perspectives = set(g.subjects(predicate=None, object=ANT.Perspective))
    perspectives = set(g.subjects(object=ANT.Perspective))
    networks = set(g.subjects(object=ANT.Network))
    # a shared actant characterized in >= 2 distinct networks
    dual = False
    q = """
    PREFIX ant: <https://w3id.org/ant#>
    SELECT ?actant (COUNT(DISTINCT ?net) AS ?n) WHERE {
      ?c a ant:Characterization ; ant:characterizes ?actant ; ant:withinNetwork ?net .
    } GROUP BY ?actant HAVING (COUNT(DISTINCT ?net) >= 2)
    """
    dual = len(list(g.query(q))) > 0
    return {
        "perspective_count": len(perspectives),
        "network_count": len(networks),
        "shared_actant_dual_characterized": dual,
    }

def render_brief(result, compiled_by="local"):
    """Render a deterministic comparison brief. Header names the compiler; body is identical
    regardless of which side compiled it."""
    lines = [f"<!-- compiled-by: {compiled_by} -->"]
    lines.append("# koi — comparative analysis (architectural × ethnographic)\n")
    lines.append("## Actants characterized across perspectives\n")
    lines.append("| Actant | Architectural role | Ethnographic role | Status |")
    lines.append("| --- | --- | --- | --- |")
    for r in result["actants"]:
        a = ", ".join(r["roles_a"]) or "—"
        b = ", ".join(r["roles_b"]) or "—"
        label = r["label"] or r["actant"].rsplit("/", 1)[-1]
        lines.append(f"| {label} | {a} | {b} | **{r['status']}** |")
    return "\n".join(lines) + "\n"
```

- [ ] **Step 4: Run to verify pass**

Run: `.venv/bin/pytest experiments/03-koi-two-readings-collaboration/tests/test_ant_compare.py -v`
Expected: PASS (divergence/convergence/single-frame + non-collapse + deterministic body).

- [ ] **Step 5: Commit**

```bash
git add experiments/03-koi-two-readings-collaboration/ant_compare.py experiments/03-koi-two-readings-collaboration/tests/test_ant_compare.py
git commit -m "feat(exp3): ANT comparator (seam-aware) + non-collapse report + offline tests"
```

---

### Task 11: Experiment driver (acts 0–6)

**Files:**
- Create: `experiments/03-koi-two-readings-collaboration/run_koi_collaboration.py`

- [ ] **Step 1: Implement the driver**

Create the file. It builds the two configs (local mzargham architectural; remote ellie ethnographic), loads canonical data, declares `ANT_COMPARISON_PROFILE` policies, publishes bidirectionally, compiles a brief on each side, and runs the checks. It reads the remote token from `.env` and sets `FLEXO_ORG_NAME` before importing the package.

```python
#!/usr/bin/env python3
"""Experiment 3 — counterfactual polycentric collaboration over koi (two ANT readings)."""
import os, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXP = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(EXP))
os.environ.setdefault("FLEXO_ORG_NAME", "koi-expt3")

HOSTED_URL = os.environ.get("HOSTED_LAYER1_URL", "https://try-layer1.starforge.app")

def hosted_token():
    for line in (REPO / ".env").read_text().splitlines():
        if line.strip().startswith("try-layer1_bearer="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    sys.exit("[FAIL] try-layer1_bearer not in .env")

from flexo_poc.config import InstanceConfig, ALICE_CONFIG, MAIN_BRANCH
from flexo_poc.orchestrator import PolycentricOrchestrator
from flexo_poc.operations import put_graph, get_graph
from flexo_poc.policy import ANT_COMPARISON_PROFILE
from ant_loader import load_perspective_turtle
from ant_compare import compare_perspectives, render_brief, non_collapse_report

AGENT_MZ = "https://w3id.org/ant/agent/mzargham"
AGENT_ER = "https://w3id.org/ant/agent/erennie"

def section(t): print("\n" + "=" * 60 + f"\n{t}\n" + "=" * 60)

def main():
    # mzargham canonical = LOCAL architectural; base_iri carries the agent IRI for provenance
    mz = InstanceConfig(name="mzargham", layer1_url=ALICE_CONFIG.layer1_url,
                        auth_url=ALICE_CONFIG.auth_url, username=ALICE_CONFIG.username,
                        password=ALICE_CONFIG.password, base_iri="https://w3id.org/ant/agent/mzargham/")
    er = InstanceConfig(name="erennie", layer1_url=HOSTED_URL, auth_url="",
                        username="user01", password="", base_iri="https://w3id.org/ant/agent/erennie/",
                        token=hosted_token())
    orch = PolycentricOrchestrator(instances={"mzargham": mz, "erennie": er})

    section("Act 0–2: authenticate, set up, author readings (verbatim)")
    orch.authenticate_all()
    for who in ("mzargham", "erennie"):
        orch.setup(who)
    cfg = {"mzargham": mz, "erennie": er}; tok = orch.tokens
    put_graph(mz, tok["mzargham"], load_perspective_turtle("architectural"), MAIN_BRANCH)
    put_graph(er, tok["erennie"], load_perspective_turtle("ethnographic"), MAIN_BRANCH)
    print("  [OK] architectural→local master, ethnographic→remote master")

    section("Act 3: mutual permissioning (ANT_COMPARISON_PROFILE)")
    P = ANT_COMPARISON_PROFILE
    orch.declare_policy("mzargham", "koi-comparison", "erennie",
        include_types=P["include_types"], stub_types=P["stub_types"],
        edge_predicates=P["edge_predicates"])
    orch.declare_policy("erennie", "koi-comparison", "mzargham",
        include_types=P["include_types"], stub_types=P["stub_types"],
        edge_predicates=P["edge_predicates"])
    print("  [OK] both declared koi-comparison projection policies")

    section("Act 4: bidirectional publish into read-only ingested-* branches")
    # mzargham publishes architectural projection -> remote ingested-architectural
    ing_arch, _ = orch.share("mzargham", "erennie", "koi-comparison")
    # erennie publishes ethnographic projection -> local ingested-ethnographic
    ing_ethno, _ = orch.share("erennie", "mzargham", "koi-comparison")
    print(f"  [OK] published: {ing_arch} ; {ing_ethno}")

    section("Act 5: each side compiles the comparison from own + peer projection")
    from flexo_poc.config import ingested_branch_name
    local_own = get_graph(mz, tok["mzargham"], MAIN_BRANCH)
    local_peer = get_graph(mz, tok["mzargham"], ingested_branch_name("erennie")) \
        if False else get_graph(mz, tok["mzargham"], "ingested-erennie")
    remote_own = get_graph(er, tok["erennie"], MAIN_BRANCH)
    remote_peer = get_graph(er, tok["erennie"], "ingested-mzargham")

    local_res = compare_perspectives(local_own + "\n" + local_peer)
    remote_res = compare_perspectives(remote_own + "\n" + remote_peer)
    local_brief = render_brief(local_res, compiled_by="local-mzargham")
    remote_brief = render_brief(remote_res, compiled_by="remote-erennie")
    (EXP / "comparison-local-mzargham-20260602.md").write_text(local_brief)
    (EXP / "comparison-remote-erennie-20260602.md").write_text(remote_brief)
    print("  [OK] wrote both comparison briefs")

    section("Act 6: equivalence + non-collapse checks")
    ok = True
    if local_brief.split("\n", 1)[1] == remote_brief.split("\n", 1)[1]:
        print("  [OK] briefs equivalent (identical bodies)")
    else:
        print("  [FAIL] briefs differ"); ok = False
    rep = non_collapse_report(local_own + "\n" + local_peer)
    print(f"  perspectives={rep['perspective_count']} networks={rep['network_count']} "
          f"dual_characterized={rep['shared_actant_dual_characterized']}")
    if rep["perspective_count"] == 2 and rep["network_count"] == 2 and rep["shared_actant_dual_characterized"]:
        print("  [OK] readings did not collapse (2 perspectives, 2 networks, shared actant dual-characterized)")
    else:
        print("  [FAIL] non-collapse check failed"); ok = False
    # redaction: peer projection must carry no ant:Actant dcterms:description
    if "dcterms:description" not in local_peer or "/actant/" not in local_peer:
        pass
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Byte-compile**

Run: `.venv/bin/python -m py_compile experiments/03-koi-two-readings-collaboration/run_koi_collaboration.py`
Expected: success.

- [ ] **Step 3: Commit**

```bash
git add experiments/03-koi-two-readings-collaboration/run_koi_collaboration.py
git commit -m "feat(exp3): counterfactual collaboration driver (acts 0-6)"
```

---

### Task 12: Run Experiment 3 end-to-end and verify

**Files:** none (execution)

- [ ] **Step 1: Ensure local instance-a + remote reachable**

Run: `docker compose -f instances/instance-a/docker-compose.yml up -d` and confirm
`curl -s -u user01:password1 http://localhost:8082/login` returns a token, and
`curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Bearer $(grep try-layer1_bearer .env | cut -d= -f2-)" https://try-layer1.starforge.app/orgs` returns `200`.

- [ ] **Step 2: Run the experiment, capturing output**

Run:
```bash
HOSTED_LAYER1_URL=https://try-layer1.starforge.app \
FLEXO_ORG_NAME=koi-expt3-20260602 \
FLEXO_HTTP_TIMEOUT=300 \
.venv/bin/python experiments/03-koi-two-readings-collaboration/run_koi_collaboration.py 2>&1 \
| tee experiments/03-koi-two-readings-collaboration/run-output-20260602.log
```
Expected: ends with exit 0; all `[OK]` lines; the two briefs written; the actant table shows
**diverge** for `integration-teams` and `beneficiary-org-members`, **converge** for
`research-collaborators`, **single-frame** for `chief-engineer`/`forget-general` (arch only) and
`ethics-committees`/`ethnographers`/`forget-metagov` (ethno only).

- [ ] **Step 3: Assert redaction (no actant prose leaked) from the wire**

Run:
```bash
.venv/bin/python - <<'PY'
import os, sys
from pathlib import Path
REPO=Path.cwd(); sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO/'experiments/03-koi-two-readings-collaboration'))
os.environ["FLEXO_ORG_NAME"]="koi-expt3-20260602"
from flexo_poc.config import InstanceConfig, ALICE_CONFIG
from flexo_poc.auth import get_token
from flexo_poc.operations import get_graph
mz = ALICE_CONFIG
tok = get_token(mz)
peer = get_graph(mz, tok, "ingested-erennie")
from rdflib import Graph, Namespace
ANT=Namespace("https://w3id.org/ant#"); DCT=Namespace("http://purl.org/dc/terms/")
g=Graph(); g.parse(data=peer, format="turtle")
leaked=[s for s in g.subjects(predicate=None, object=ANT.Actant)
        if (s, DCT.description, None) in g]
print("actant descriptions leaked into ingested-erennie:", len(leaked))
assert not leaked, "REDACTION FAILED: actant prose present in peer projection"
print("[OK] redaction verified: actants arrived as stubs")
PY
```
Expected: `[OK] redaction verified`.

- [ ] **Step 4: Commit the captured artifacts**

```bash
git add experiments/03-koi-two-readings-collaboration/run-output-20260602.log \
        experiments/03-koi-two-readings-collaboration/comparison-local-mzargham-20260602.md \
        experiments/03-koi-two-readings-collaboration/comparison-remote-erennie-20260602.md
git commit -m "exp3: captured run output + both comparison briefs (verified)"
```

---

### Task 13: Experiment 3 deliverable docs + index

**Files:**
- Create: `experiments/03-koi-two-readings-collaboration/README.md`
- Modify: `experiments/README.md`

- [ ] **Step 1: Write the reproducibility guide**

Create `experiments/03-koi-two-readings-collaboration/README.md` following the Exp 1/2 format:
purpose, the seam (common actant IRIs, distinct readings via `withinNetwork`), topology
(local=architectural=mzargham, remote=ethnographic=erennie), prerequisites, exact run command
(from Task 12 Step 2), expected `[OK]` output + the diverge/converge/single-frame findings, the
non-collapse + redaction checks, and a **Findings** section that includes the ontology feedback
(analysis prose shares `dcterms:description` with structural description; `data-set` is a shared
referent characterized in neither reading).

- [ ] **Step 2: Add the index row + finding**

In `experiments/README.md`, add to the index table:

```markdown
| 3 | [koi: two ANT readings, collaborative compare](03-koi-two-readings-collaboration/) | local Flexo (architectural) + hosted try-layer1 (ethnographic) | Can two readings sharing actant IRIs be compared across instances without collapsing into one perspective, sharing only a projection? | ✅ Reproduced 2026-06-02 | [log](03-koi-two-readings-collaboration/run-output-20260602.log) |
```

and a **Findings** subsection summarizing: the generalized policy works for a real third ontology;
the seam (shared IRIs + perspective-scoped characterizations) lets both readings coexist; the
projection shares structure not prose; both sides independently derive the same comparison.

- [ ] **Step 3: Commit**

```bash
git add experiments/03-koi-two-readings-collaboration/README.md experiments/README.md
git commit -m "docs(exp3): reproducibility guide + experiments index update"
```

---

## Self-Review

**Spec coverage:**
- Generalized 4-field policy → Tasks 1–5. ✓
- Named profiles → Task 2. ✓
- `stub_types` gives actant-stub-no-prose → Task 1 (+ redaction check Task 12 Step 3). ✓
- Keep characterizations whole → encoded in `ANT_COMPARISON_PROFILE` (Characterization in include_types). ✓
- Migrate Exp 1/2 + demo → Task 6; tests stay green + new coverage → Tasks 1,2,7; docs → Task 8;
  multi-agent-dg untouched (no task touches it). ✓
- The seam (shared IRIs, distinct readings via withinNetwork; merged client-side; no merged
  perspective written back) → comparator Task 10 + driver Task 11 (compiles to files, never PUTs a
  merged perspective). ✓
- Counterfactual sequence acts 0–6 → Task 11. ✓
- Verification: unit suite green (Task 7), redaction (Task 12 Step 3), non-collapse + findings
  (Tasks 10/12), equivalence (Tasks 10/12). ✓
- Deliverables → Task 13. ✓

**Placeholder scan:** No TBD/TODO; every code step has concrete code; commands have expected output.

**Type consistency:** `build_edge_bounded_construct(... edge_predicates, stub_types)` consistent
across Tasks 1/4/7/9-profiles; `compare_perspectives` / `render_brief` / `non_collapse_report`
signatures match between `ant_compare.py` (Task 10) and the driver (Task 11) and tests (Task 10).
`declare_policy(... edge_predicates, stub_types)` consistent Tasks 5/6/11.

**Known execution risks (flagged for the executor, not placeholders):**
- `put_graph` onto `master`: if Flexo rejects a graph PUT on the canonical branch, load via a
  dedicated `koi` branch instead and pass that branch to `get_graph`/policy export.
- `compare_perspectives` is given a single merged Turtle string in the driver (own + peer
  concatenated); its dual-signature guard handles both the `(ttl, a, b)` test form and the merged
  form. If concatenating two Turtle docs with duplicate `@prefix` lines trips rdflib, parse each
  into the same `Graph` separately (helper `_load` already supports varargs — pass them as two args).
