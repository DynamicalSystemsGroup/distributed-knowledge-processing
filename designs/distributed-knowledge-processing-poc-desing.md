# Distributed Knowledge Processing POC Design

## 1. Overview

### 1.1 Purpose

This document describes the design for a Proof of Concept (POC) demonstrating **polycentric knowledge processing** using two independent Flexo MMS instances. The POC re-implements the [multi-agent-dg](https://github.com/DynamicalSystemsGroup/multi-agent-dg) demonstration, replacing Python-based in-memory RDF graphs with persistent Flexo MMS instances.

### 1.2 Goals

1. **Demonstrate polycentricity**: Two autonomous knowledge systems (Flexo instances), each with its own "center," coordinated through a holonic overlay rather than merged into a single distributed system.

2. **Preserve epistemic provenance**: When knowledge transfers between instances, the source and conditions of transfer remain legible in the receiving system.

3. **Implement policy-controlled sharing**: Agents declare what they are willing to share, with whom, and under what conditions. The system enforces these policies at the boundary.

4. **Validate the architecture**: Prove that the multi-agent-dg patterns (identity, policy, edge-bounding) translate to production-grade knowledge management infrastructure.

### 1.3 Non-Goals (for this POC)

- Production security (authentication federation, encrypted transport)
- Horizontal scaling of Flexo instances
- Real-time synchronization or event-driven updates
- Full SHACL validation within Flexo (deferred to orchestration layer)

---

## 2. Architecture

### 2.1 Conceptual Mapping

| multi-agent-dg Concept | Flexo POC Implementation |
|------------------------|--------------------------|
| `Agent` dataclass | `FlexoAgent` class wrapping a Flexo instance |
| `Agent.namespace` | Flexo instance base URL + org/repo path |
| `Agent.uri` | `{namespace}/users/{agent-id}` |
| `DiscourseGraph._store` | Flexo repository branches (via SPARQL endpoints) |
| `DiscourseGraph._policy` | Local Python `rdflib.Graph` (never sent to Flexo) |
| Named graph `graph/local` | Flexo branch `master` in agent's repo |
| Named graph `graph/ingested-{source}` | Flexo branch `ingested-{source}` in agent's repo |
| `export_policy()` | SPARQL CONSTRUCT against Flexo + local filtering |
| `ingest()` | SPARQL UPDATE to create branch + load triples |
| Pydantic models | Unchanged (generate triples for Flexo insertion) |

### 2.2 System Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        Orchestration Layer (Python)                      │
│                                                                          │
│  ┌─────────────────┐              ┌─────────────────┐                   │
│  │   FlexoAgent    │              │   FlexoAgent    │                   │
│  │     "Alice"     │              │      "Bob"      │                   │
│  │                 │              │                 │                   │
│  │ ┌─────────────┐ │              │ ┌─────────────┐ │                   │
│  │ │ _policy     │ │   sharing    │ │ _policy     │ │                   │
│  │ │ (rdflib)    │ │◄────────────►│ │ (rdflib)    │ │                   │
│  │ │ LOCAL ONLY  │ │   protocol   │ │ LOCAL ONLY  │ │                   │
│  │ └─────────────┘ │              │ └─────────────┘ │                   │
│  └────────┬────────┘              └────────┬────────┘                   │
│           │ Flexo API                      │ Flexo API                  │
│           │ (REST + SPARQL)                │ (REST + SPARQL)            │
└───────────┼────────────────────────────────┼────────────────────────────┘
            │                                │
            ▼                                ▼
┌───────────────────────┐        ┌───────────────────────┐
│   Flexo Instance A    │        │   Flexo Instance B    │
│   (Docker container)  │        │   (Docker container)  │
│                       │        │                       │
│  ┌─────────────────┐  │        │  ┌─────────────────┐  │
│  │ Layer1 Service  │  │        │  │ Layer1 Service  │  │
│  │   Port 8080     │  │        │  │   Port 8180     │  │
│  └────────┬────────┘  │        │  └────────┬────────┘  │
│           │           │        │           │           │
│  ┌────────▼────────┐  │        │  ┌────────▼────────┐  │
│  │  Fuseki (3030)  │  │        │  │  Fuseki (3130)  │  │
│  │  Quad Store     │  │        │  │  Quad Store     │  │
│  └─────────────────┘  │        │  └─────────────────┘  │
│                       │        │                       │
│  Network: instance-a  │        │  Network: instance-b  │
└───────────────────────┘        └───────────────────────┘
        ISOLATED                         ISOLATED
```

### 2.3 Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Policy stays in Python** | Policies are never stored in Flexo. This preserves INV-P3 (structural isolation) and keeps policy logic auditable in the orchestration layer. |
| **Flexo branches as named graphs** | Flexo's branch model maps naturally to named graphs. `master` = local content, `ingested-{source}` = content from other agents. |
| **SPARQL CONSTRUCT for export** | Flexo exposes SPARQL endpoints. We can run the same CONSTRUCT queries that multi-agent-dg generates. |
| **Orchestration layer mediates all sharing** | No direct Flexo-to-Flexo communication. The Python layer enforces policies and adds provenance during transfer. |
| **Pydantic models unchanged** | The `.to_triples()` method produces RDF that works with any triple store. No model changes needed. |

---

## 3. Component Design

### 3.1 FlexoAgent Class

Replaces `Agent` dataclass with Flexo connectivity:

```python
@dataclass
class FlexoAgent:
    """An agent backed by a Flexo MMS instance."""

    name: str                          # "Alice", "Bob"
    flexo_base_url: str                # "http://localhost:8080"
    auth_url: str                      # "http://localhost:8082"
    org_id: str                        # "poc-org"
    repo_id: str                       # "alice-knowledge"
    credentials: tuple[str, str]       # ("user01", "password1")

    _token: str = field(default=None, init=False)

    @property
    def namespace(self) -> str:
        """Base namespace for all URIs minted by this agent."""
        return f"{self.flexo_base_url}/orgs/{self.org_id}/repos/{self.repo_id}/"

    @property
    def uri(self) -> URIRef:
        """Agent's identity URI."""
        return URIRef(f"{self.namespace}agent")

    def node_uri(self, local_id: str) -> URIRef:
        """Mint a URI for a discourse node."""
        return URIRef(f"{self.namespace}node/{local_id}")

    def branch_uri(self, branch: str = "master") -> URIRef:
        """URI for a branch (maps to named graph concept)."""
        return URIRef(f"{self.namespace}branches/{branch}")

    def authenticate(self) -> str:
        """Get JWT token from auth service."""
        # POST to auth_url/login with basic auth
        # Store and return token

    def sparql_query(self, query: str, branch: str = "master") -> Graph:
        """Execute SPARQL query against Flexo instance."""
        # Use Layer1 SPARQL endpoint

    def sparql_update(self, update: str, branch: str = "master") -> bool:
        """Execute SPARQL UPDATE against Flexo instance."""
        # Use Layer1 SPARQL endpoint
```

### 3.2 FlexoDiscourseGraph Class

Replaces `DiscourseGraph` with Flexo-backed storage:

```python
class FlexoDiscourseGraph:
    """Discourse graph backed by a Flexo MMS instance."""

    def __init__(
        self,
        agent: FlexoAgent,
        ontology: Graph,
        shapes: Graph,
    ):
        self._agent = agent
        self._ontology = ontology      # Read-only, for validation
        self._shapes = shapes          # Read-only, for validation
        self._policy = Graph()         # LOCAL ONLY - never sent to Flexo (INV-P3)

        # Ensure org and repo exist in Flexo
        self._ensure_infrastructure()

    # ─────────────────────────────────────────────────────────────
    # Write Operations (delegate to Flexo)
    # ─────────────────────────────────────────────────────────────

    def add(self, node: DiscourseNode, branch: str = "master") -> URIRef:
        """Add a discourse node to Flexo."""
        # 1. Mint URI using agent.node_uri()
        # 2. Generate triples via node.to_triples(uri)
        # 3. Add dg:created timestamp
        # 4. Execute SPARQL INSERT DATA against Flexo
        # 5. Return minted URI

    def add_edge(
        self,
        subject: URIRef,
        predicate: URIRef,
        obj: URIRef,
        branch: str = "master"
    ) -> None:
        """Add a discourse edge to Flexo."""
        # 1. Validate domain/range (query Flexo for types)
        # 2. Execute SPARQL INSERT DATA

    # ─────────────────────────────────────────────────────────────
    # Read Operations (query Flexo)
    # ─────────────────────────────────────────────────────────────

    def nodes(self, type_uri: URIRef = None, branch: str = "master") -> list[URIRef]:
        """List discourse nodes in Flexo."""
        # SPARQL SELECT for nodes of type

    def node_data(self, node_uri: URIRef) -> dict:
        """Get full data for a node."""
        # SPARQL DESCRIBE or CONSTRUCT

    def discourse_edges(self, branch: str = "master") -> list[tuple]:
        """List all discourse edges."""
        # SPARQL SELECT WHERE { ?s ?p ?o . FILTER(?p IN (...)) }

    # ─────────────────────────────────────────────────────────────
    # Policy Operations (LOCAL - never touches Flexo)
    # ─────────────────────────────────────────────────────────────

    def declare_sharing_policy(
        self,
        name: str,
        grantee_uri: URIRef,
        source_branch: str = "master",
        include_types: list[URIRef] = None,
        include_nodes: list[URIRef] = None,
        exclude_nodes: list[URIRef] = None,
    ) -> URIRef:
        """Declare a sharing policy (stored locally, not in Flexo)."""
        # Write to self._policy (rdflib.Graph)
        # Returns policy URI

    def _compile_policy(self, policy_uri: URIRef) -> tuple[set[URIRef], str]:
        """Compile policy to permitted set and SPARQL CONSTRUCT."""
        # 1. Read policy from self._policy
        # 2. Query Flexo for nodes matching include_types
        # 3. Apply exclusions
        # 4. Generate edge-bounded SPARQL CONSTRUCT
        # Returns (permitted_set, sparql_string)

    def export_policy(
        self,
        policy_name: str,
        grantee_uri: URIRef
    ) -> tuple[Graph, str]:
        """Export subgraph according to policy."""
        # 1. Compile policy
        # 2. Execute SPARQL CONSTRUCT against Flexo
        # 3. Apply edge-bounding filter
        # 4. Assert invariants (INV-P1, INV-P2)
        # Returns (exported_graph, sparql_string)

    # ─────────────────────────────────────────────────────────────
    # Ingestion (write to Flexo with provenance)
    # ─────────────────────────────────────────────────────────────

    def ingest(
        self,
        subgraph: Graph,
        source_agent_uri: URIRef
    ) -> URIRef:
        """Ingest a subgraph from another agent into Flexo."""
        # 1. Create branch "ingested-{source_name}" if not exists
        # 2. For each discourse node in subgraph:
        #    - Add rdf:type dg:IngestedNode
        #    - Add prov:wasAttributedTo source_agent_uri
        #    - Add dg:ingestedAt timestamp
        # 3. SPARQL INSERT DATA to Flexo branch
        # Returns branch URI

    def pull_from(
        self,
        source: 'FlexoDiscourseGraph',
        policy_name: str
    ) -> tuple[URIRef, str]:
        """Pull data from another agent according to their policy."""
        # 1. source.export_policy(policy_name, self._agent.uri)
        # 2. self.ingest(exported, source._agent.uri)
        # Returns (branch_uri, sparql_string)
```

### 3.3 Flexo API Integration

The Flexo Layer1 service exposes REST endpoints. Key operations:

| Operation | Flexo API | Notes |
|-----------|-----------|-------|
| Create org | `PUT /orgs/{org-id}` | RDF body with org metadata |
| Create repo | `PUT /orgs/{org-id}/repos/{repo-id}` | RDF body with repo metadata |
| Create branch | `PUT /orgs/{org-id}/repos/{repo-id}/branches/{branch-id}` | From existing ref |
| SPARQL Query | `POST /orgs/{org-id}/repos/{repo-id}/branches/{branch}/query` | SPARQL SELECT/CONSTRUCT |
| SPARQL Update | `POST /orgs/{org-id}/repos/{repo-id}/branches/{branch}/update` | SPARQL INSERT/DELETE |
| Load model | `PUT /orgs/{org-id}/repos/{repo-id}/branches/{branch}/graph` | RDF body |

All requests require `Authorization: Bearer {token}` header.

---

## 4. Policy Mechanism

### 4.1 Policy Storage (Unchanged from multi-agent-dg)

Policies are stored in `self._policy` (a local `rdflib.Graph`), **never** sent to Flexo:

```turtle
<alice/policy/evidence-sharing>
    a dg:SharingPolicy ;
    dg:policyName "evidence-sharing" ;
    dg:grantee <bob/agent> ;
    dg:sourceBranch "master" ;
    dg:created "2026-05-29T..." ;
    dg:includesType dg:Evidence ;
    dg:excludesNode <alice/node/e2-...> .
```

### 4.2 Policy Compilation

The `_compile_policy()` method:

1. **Read policy** from local `_policy` graph
2. **Query Flexo** for nodes matching `includesType` in `sourceBranch`
3. **Compute permitted set**: `(type_matches ∪ explicit_includes) \ excludes`
4. **Generate SPARQL CONSTRUCT** with edge-bounding filter

### 4.3 Edge-Bounding Rule

A triple `(s, p, o)` is exported iff:
- `s ∈ permitted` AND
- (`isLiteral(o)` OR `p ∉ DISCOURSE_PREDICATES` OR `o ∈ permitted`)

This prevents discourse edges from crossing the policy boundary.

### 4.4 Policy Invariants

| Invariant | Enforcement |
|-----------|-------------|
| **INV-P1**: No excluded node in export | Post-condition check after CONSTRUCT |
| **INV-P2**: Discourse edge endpoints bounded | Post-condition check after filtering |
| **INV-P3**: Policy never in Flexo | `_policy` is never passed to any Flexo API call |

---

## 5. Data Flow

### 5.1 Node Creation Flow

```
User Code                    FlexoDiscourseGraph              Flexo Instance
    │                              │                               │
    │  alice_dg.add(Question(...)) │                               │
    │─────────────────────────────►│                               │
    │                              │  mint URI                     │
    │                              │  node.to_triples(uri)         │
    │                              │  add dg:created               │
    │                              │                               │
    │                              │  SPARQL INSERT DATA           │
    │                              │──────────────────────────────►│
    │                              │                               │  write to quad store
    │                              │              OK               │
    │                              │◄──────────────────────────────│
    │           URIRef             │                               │
    │◄─────────────────────────────│                               │
```

### 5.2 Policy-Controlled Sharing Flow

```
Alice's Code         Alice's FlexoDiscourseGraph    Bob's FlexoDiscourseGraph    Bob's Flexo
    │                         │                              │                        │
    │  export_policy(         │                              │                        │
    │    "evidence-sharing",  │                              │                        │
    │    bob.uri)             │                              │                        │
    │────────────────────────►│                              │                        │
    │                         │                              │                        │
    │                         │  1. Read policy from _policy │                        │
    │                         │  2. Query Flexo for nodes    │                        │
    │                         │     ──────────────────────►  │                        │
    │                         │     ◄──────────────────────  │                        │
    │                         │  3. Compute permitted set    │                        │
    │                         │  4. Generate SPARQL CONSTRUCT│                        │
    │                         │  5. Execute against Flexo    │                        │
    │                         │     ──────────────────────►  │                        │
    │                         │     ◄──────────────────────  │                        │
    │                         │  6. Apply edge-bounding      │                        │
    │                         │  7. Assert invariants        │                        │
    │                         │                              │                        │
    │   (exported_graph,      │                              │                        │
    │    sparql_string)       │                              │                        │
    │◄────────────────────────│                              │                        │
    │                         │                              │                        │
    │  bob_dg.ingest(         │                              │                        │
    │    exported_graph,      │                              │                        │
    │    alice.uri)           │                              │                        │
    │─────────────────────────┼─────────────────────────────►│                        │
    │                         │                              │                        │
    │                         │                              │  1. Create branch      │
    │                         │                              │     "ingested-alice"   │
    │                         │                              │  ─────────────────────►│
    │                         │                              │  ◄─────────────────────│
    │                         │                              │  2. Add provenance     │
    │                         │                              │     to each node       │
    │                         │                              │  3. SPARQL INSERT      │
    │                         │                              │  ─────────────────────►│
    │                         │                              │  ◄─────────────────────│
    │                         │                              │                        │
    │           branch_uri    │                              │                        │
    │◄────────────────────────┼──────────────────────────────│                        │
```

### 5.3 Provenance After Ingestion

When Bob ingests Alice's E1:

```turtle
# In Bob's Flexo, branch "ingested-alice":

<alice/node/e1-deltav-...>
    rdf:type dg:Evidence ;
    rdf:type dg:DiscourseNode ;
    rdf:type dg:IngestedNode ;           # Added by ingest()
    prov:wasAttributedTo <alice/agent> ; # Added by ingest()
    dg:ingestedAt "2026-05-29T..." ;     # Added by ingest()
    dg:content "Delta-V budget analysis shows..." ;
    rdfs:label "E1-DeltaV" ;
    dg:created "2026-05-29T..." .        # Original creation time
```

---

## 6. Demo Scenario (5 Acts)

The POC will implement the same 5-act narrative as multi-agent-dg:

### Act 1: Setup
- Initialize FlexoAgent for Alice (Instance A) and Bob (Instance B)
- Create orgs and repos in each Flexo instance
- Load ontologies (dg:, eng:)

### Act 2: Individual Graph Building
- Alice creates: Q1 (Question), C1, C2 (Claims), E1, E2 (Evidence), D1 (Decision)
- Bob creates: Q2 (Question), C3 (Claim), E3 (Evidence)
- Both verify their graphs (SHACL validation via orchestration layer)

### Act 3: Policy Declaration
- Alice declares Policy A: share E1 with Bob (type=Evidence, exclude=E2)
- Alice declares Policy B: share C1 with Bob (isolated claim, no evidence chain)
- Inspect policy RDF and compiled SPARQL

### Act 4: Sharing
- Alice exports under Policy A → Bob ingests E1 with provenance
- Alice exports under Policy B → Bob ingests C1 (no supporting evidence)
- Bob creates A1 (Assumption) derived from C1, acknowledging epistemic gap
- Bob creates D2 justified by: C3, E3, E1* (ingested), A1

### Act 5: Verification
- Visualize both graphs showing local vs. ingested nodes
- Verify epistemic status: which knowledge has full provenance, which is assumed
- Demonstrate that changes in Alice don't automatically propagate to Bob (polycentric isolation)

---

## 7. Implementation Phases

### Phase 1: Foundation
- [ ] Create `flexo_agent.py` with FlexoAgent class
- [ ] Implement authentication and basic API calls
- [ ] Create org/repo/branch management methods
- [ ] Test with existing Flexo instances

### Phase 2: Core Operations
- [ ] Create `flexo_graph.py` with FlexoDiscourseGraph class
- [ ] Implement `add()` for node creation
- [ ] Implement `add_edge()` for edge creation
- [ ] Implement query methods (`nodes()`, `node_data()`, `discourse_edges()`)
- [ ] Port Pydantic models from multi-agent-dg (unchanged)

### Phase 3: Policy Mechanism
- [ ] Implement `declare_sharing_policy()` (local storage)
- [ ] Implement `_compile_policy()` (permitted set + SPARQL generation)
- [ ] Implement `export_policy()` with edge-bounding
- [ ] Implement invariant assertions

### Phase 4: Ingestion
- [ ] Implement branch creation for ingested content
- [ ] Implement provenance wrapping (IngestedNode, prov:wasAttributedTo)
- [ ] Implement `ingest()` method
- [ ] Implement `pull_from()` convenience method

### Phase 5: Demo Notebook
- [ ] Create Marimo notebook implementing 5-act scenario
- [ ] Add visualization (NetworkX + Matplotlib)
- [ ] Add verification reporting
- [ ] Document the demo flow

### Phase 6: Validation
- [ ] Verify all policy invariants hold
- [ ] Test edge cases (empty policies, overlapping grants)
- [ ] Demonstrate isolation (changes in A don't affect B)
- [ ] Performance baseline (round-trip latency)

---

## 8. File Structure

```
distributed-knowledge-processing/
├── CLAUDE.md
├── design/
│   └── distributed-knowledge-processing-poc-desing.md  # This document
├── instances/
│   ├── instance-a/                    # Flexo Instance A (Alice)
│   └── instance-b/                    # Flexo Instance B (Bob)
├── multi-agent-dg/                    # Reference implementation
├── src/
│   └── polycentric_flexo/
│       ├── __init__.py
│       ├── flexo_agent.py             # FlexoAgent class
│       ├── flexo_graph.py             # FlexoDiscourseGraph class
│       ├── policy.py                  # Policy constants and helpers
│       ├── models.py                  # Pydantic models (from multi-agent-dg)
│       ├── namespaces.py              # RDF namespace definitions
│       ├── ontology.py                # OWL ontology loading
│       ├── shapes.py                  # SHACL shapes loading
│       └── viz.py                     # Visualization helpers
├── notebooks/
│   └── polycentric_demo.py            # Marimo notebook (5 acts)
├── tests/
│   ├── test_flexo_agent.py
│   ├── test_flexo_graph.py
│   ├── test_policy.py
│   └── test_sharing.py
└── pyproject.toml
```

---

## 9. Dependencies

```toml
[project]
dependencies = [
    "rdflib>=7.0.0",
    "pyshacl>=0.25.0",
    "pydantic>=2.0.0",
    "httpx>=0.27.0",          # For Flexo API calls
    "marimo>=0.8.0",          # For demo notebook
    "networkx>=3.0",          # For visualization
    "matplotlib>=3.8.0",      # For visualization
]
```

---

## 10. Success Criteria

1. **Functional**: The 5-act demo runs end-to-end with two Flexo instances
2. **Correct**: All policy invariants (INV-P1, INV-P2, INV-P3) are enforced
3. **Isolated**: Changes in Instance A do not appear in Instance B unless explicitly shared
4. **Traceable**: All ingested knowledge has PROV-O provenance linking to source agent
5. **Inspectable**: Policies, SPARQL queries, and RDF artifacts can be examined at each step

---

## 11. Design Decisions (Resolved)

1. **Named Graphs**: Use Flexo's native named graph support (not branches) for `graph/local` vs `graph/ingested-*` separation.

2. **SHACL Validation**: Handle in Flexo, not orchestration layer. Orchestration should be as thin as possible.

3. **Ontology Storage**: Load into Flexo. Orchestration layer should be minimal; Python may be factored out.

4. **Conflict Resolution**: Out of scope for this POC. Ingested content treated as read-only.

## 12. Remaining Questions

1. **Flexo named graph API**: Verify exact API calls for creating/querying named graphs in Flexo Layer1.

2. **SHACL in Flexo**: Confirm Flexo supports SHACL validation natively and how to configure it.

3. **Ontology loading**: Determine mechanism to load dg:/eng: ontologies into Flexo at startup.

4. **Minimum orchestration**: Define what Python is still needed (likely: auth, policy computation, cross-instance coordination only)

---

## 13. References

- [multi-agent-dg repository](https://github.com/DynamicalSystemsGroup/multi-agent-dg)
- [Flexo MMS Layer1 OpenAPI](https://www.openmbee.org/flexo-mms-layer1-openapi/)
- [Flexo MMS Deployment Guide](https://flexo-mms-deployment-guide.readthedocs.io/)
- [PROV-O Ontology](https://www.w3.org/TR/prov-o/)
- [SHACL Specification](https://www.w3.org/TR/shacl/)
