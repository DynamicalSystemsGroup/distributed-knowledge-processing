# Detailed Design: Polycentric Discourse Graph on Flexo MMS

## Overview

This document describes the design for porting the multi-agent discourse graph POC (`./multi-agent-dg`) to run on two independent Flexo MMS instances, with Alice on instance-a and Bob on instance-b.

### Design Principles

1. **Thin Orchestration Layer**: Minimize Python code; leverage Flexo's native RDF/SPARQL capabilities
2. **Flexo-First**: Use Flexo APIs for storage, querying, and updates rather than in-memory rdflib
3. **POC Simplicity**: Favor clarity over efficiency/resilience; explicit over clever
4. **Polycentric Separation**: Each agent maintains full autonomy; no shared backend

---

## 1. Conceptual Mapping: POC to Flexo

### 1.1 Current POC Architecture (multi-agent-dg)

```
+-------------------------------------------------------------+
|                    Python Process                            |
|  +----------------------+     +----------------------+      |
|  |   alice_dg           |     |   bob_dg             |      |
|  |   (DiscourseGraph)   |     |   (DiscourseGraph)   |      |
|  |  +----------------+  |     |  +----------------+  |      |
|  |  | _store         |  |     |  | _store         |  |      |
|  |  | (Conjunctive   |  |     |  | (Conjunctive   |  |      |
|  |  |  Graph)        |  |     |  |  Graph)        |  |      |
|  |  |  - graph/local |  |     |  |  - graph/local |  |      |
|  |  |  - graph/ing.* |  |     |  |  - graph/ing.* |  |      |
|  |  +----------------+  |     |  +----------------+  |      |
|  |  +----------------+  |     |  +----------------+  |      |
|  |  | _policy        |  |     |  | _policy        |  |      |
|  |  | (isolated RDF) |  |     |  | (isolated RDF) |  |      |
|  |  +----------------+  |     |  +----------------+  |      |
|  +----------------------+     +----------------------+      |
|                     ^ sharing via Python ^                   |
+-------------------------------------------------------------+
```

### 1.2 Target Flexo Architecture

```
+-----------------------------------------------------------------------------+
|                         Thin Orchestration Layer (Python)                    |
|                    (HTTP calls only, no RDF manipulation)                    |
+--------------------------------+--------------------------------------------+
                                 |
          +----------------------+----------------------+
          |                      |                      |
          v                      |                      v
+---------------------+          |          +---------------------+
|   Instance A        |          |          |   Instance B        |
|   (Alice)           |          |          |   (Bob)             |
|   localhost:8080    |          |          |   localhost:8180    |
|  +---------------+  |          |          |  +---------------+  |
|  | Flexo Layer1  |  |          |          |  | Flexo Layer1  |  |
|  |   - orgs      |  |          |          |  |   - orgs      |  |
|  |   - repos     |  |          |          |  |   - repos     |  |
|  |   - branches  |  |          |          |  |   - branches  |  |
|  |   - SPARQL    |<-+----------+----------+->|   - SPARQL    |  |
|  +---------------+  |    RDF   |          |  +---------------+  |
|         |           |  Transfer|          |         |           |
|         v           |          |          |         v           |
|  +---------------+  |          |          |  +---------------+  |
|  | Apache Fuseki |  |          |          |  | Apache Fuseki |  |
|  | (Quad Store)  |  |          |          |  | (Quad Store)  |  |
|  | localhost:3030|  |          |          |  | localhost:3130|  |
|  +---------------+  |          |          |  +---------------+  |
+---------------------+          |          +---------------------+
                                 |
                    Network Boundary (explicit)
```

### 1.3 Mapping Table

| POC Concept | Flexo Equivalent | Notes |
|-------------|------------------|-------|
| `Agent` | Flexo instance (entire deployment) | Alice = instance-a, Bob = instance-b |
| `_store` (ConjunctiveGraph) | Flexo repo + branches | One repo per agent, branches for graph separation |
| `graph/local` | Branch `main` in discourse repo | Agent's authoritative content |
| `graph/ingested-{source}` | Branch `ingested-{source}` | One branch per source agent |
| `_policy` | Branch `policies` or separate repo | Structurally isolated from discourse data |
| `add(node)` | SPARQL UPDATE via Flexo API | `INSERT DATA { ... }` |
| `add_edge(s, p, o)` | SPARQL UPDATE via Flexo API | `INSERT DATA { <s> <p> <o> }` |
| `nodes()` | SPARQL SELECT via Flexo API | `SELECT ?node WHERE { ?node a dg:DiscourseNode }` |
| `export_policy()` | SPARQL CONSTRUCT via Flexo API | Returns RDF graph |
| `ingest()` | PUT/POST to target instance | RDF transferred via orchestration layer |
| `verify()` | SHACL validation (orchestration) | Could be Flexo-side or orchestration-side |

---

## 2. Data Organization in Flexo

### 2.1 Namespace Strategy

Each instance uses its own namespace prefix, mirroring the POC pattern:

```
Instance A (Alice):
  Base IRI: http://alice.example.org/
  Nodes:    http://alice.example.org/node/{type}-{uuid8}
  Graphs:   http://alice.example.org/graph/{name}

Instance B (Bob):
  Base IRI: http://bob.example.org/
  Nodes:    http://bob.example.org/node/{type}-{uuid8}
  Graphs:   http://bob.example.org/graph/{name}
```

### 2.2 Flexo Organization Structure

Each Flexo instance uses identical org/repo structure:

```
/orgs/discourse/
  +-- /repos/knowledge/
        +-- /branches/main           <-- Agent's local discourse graph
        +-- /branches/policies       <-- Sharing policies (isolated)
        +-- /branches/ontology       <-- dg: + eng: ontologies
        +-- /branches/ingested-{src} <-- Created on first ingest from {src}
```

**Why this structure:**
- `main` branch holds authoritative content (Questions, Claims, Evidence, Decisions)
- `policies` branch provides structural isolation (INV-P3 from POC)
- `ontology` branch stores schemas once, queryable for validation
- `ingested-*` branches created dynamically, one per source agent

### 2.3 Named Graph Usage Within Branches

Within the `main` branch, we use explicit named graphs via SPARQL for finer organization:

```sparql
# Alice's main branch contains:
GRAPH <http://alice.example.org/graph/local> {
    <http://alice.example.org/node/q1-abc12345> a dg:Question ;
        dg:content "What propulsion architecture?" ;
        rdfs:label "PropArch" .
    # ... other discourse nodes
}

GRAPH <http://alice.example.org/graph/metadata> {
    # Creation timestamps, etags, etc.
}
```

**Rationale**: Flexo branches provide version control; named graphs within branches provide logical separation. This mirrors how the POC uses named graphs within a ConjunctiveGraph.

---

## 3. Ontology and Schema Loading

### 3.1 Initial Setup (One-time per Instance)

On instance initialization, load the discourse graph ontologies:

```
PUT /orgs/discourse/repos/knowledge/branches/ontology/graph
Content-Type: text/turtle

# Combined dg: + eng: ontology (from multi-agent-dg/discourse_graph/ontology_*.py)
@prefix dg: <http://discoursegraphs.io/ontology/> .
@prefix eng: <http://discoursegraphs.io/engineering/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
...
```

### 3.2 Ontology Contents

The ontology branch contains:
1. Base discourse graph vocabulary (`dg:Question`, `dg:Claim`, `dg:Evidence`, `dg:Source`)
2. Engineering extension (`eng:Decision`, `eng:Assumption`)
3. Relation vocabulary (`dg:supports`, `dg:opposes`, `dg:informs`, `eng:decision`, `eng:opens`, `eng:justification`)
4. Provenance predicates (`prov:wasAttributedTo`, `dg:ingestedAt`)

---

## 4. Core Operations via Flexo API

### 4.1 Authentication

```python
def get_token(instance_url: str, username: str, password: str) -> str:
    """Get JWT token from Flexo auth service."""
    # Instance A: http://localhost:8082/login
    # Instance B: http://localhost:8182/login
    auth_port = 8082 if "8080" in instance_url else 8182
    response = requests.get(
        f"http://localhost:{auth_port}/login",
        auth=(username, password)
    )
    return response.json()["token"]
```

### 4.2 Adding a Discourse Node

**POC equivalent**: `dg.add(Question(label="PropArch", content="..."))`

**Flexo implementation**:
```python
def add_node(instance_url: str, token: str, node_turtle: str) -> None:
    """Add a discourse node via SPARQL UPDATE."""
    sparql = f"""
    PREFIX dg: <http://discoursegraphs.io/ontology/>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
    PREFIX prov: <http://www.w3.org/ns/prov#>

    INSERT DATA {{
        GRAPH <http://alice.example.org/graph/local> {{
            {node_turtle}
        }}
    }}
    """
    requests.post(
        f"{instance_url}/orgs/discourse/repos/knowledge/branches/main/update",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/sparql-update"
        },
        data=sparql
    )
```

### 4.3 Adding an Edge

**POC equivalent**: `dg.add_edge(e1, DG.supports, c1)`

**Flexo implementation**:
```python
def add_edge(instance_url: str, token: str,
             subject_uri: str, predicate_uri: str, object_uri: str) -> None:
    """Add a discourse edge via SPARQL UPDATE."""
    sparql = f"""
    INSERT DATA {{
        GRAPH <http://alice.example.org/graph/local> {{
            <{subject_uri}> <{predicate_uri}> <{object_uri}> .
        }}
    }}
    """
    requests.post(
        f"{instance_url}/orgs/discourse/repos/knowledge/branches/main/update",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/sparql-update"
        },
        data=sparql
    )
```

### 4.4 Querying Nodes

**POC equivalent**: `dg.nodes()` or `dg.nodes(node_type=DG.Question)`

**Flexo implementation**:
```python
def query_nodes(instance_url: str, token: str,
                node_type: str = None) -> List[dict]:
    """Query discourse nodes via SPARQL SELECT."""
    type_filter = f"?node a <{node_type}> ." if node_type else ""
    sparql = f"""
    PREFIX dg: <http://discoursegraphs.io/ontology/>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

    SELECT ?node ?type ?label ?content
    FROM <http://alice.example.org/graph/local>
    WHERE {{
        ?node a ?type .
        ?type rdfs:subClassOf* dg:DiscourseNode .
        {type_filter}
        OPTIONAL {{ ?node rdfs:label ?label }}
        OPTIONAL {{ ?node dg:content ?content }}
    }}
    """
    response = requests.post(
        f"{instance_url}/orgs/discourse/repos/knowledge/branches/main/query",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/sparql-query",
            "Accept": "application/sparql-results+json"
        },
        data=sparql
    )
    return response.json()["results"]["bindings"]
```

---

## 5. Sharing Mechanism

This is the core of the polycentric design. The POC implements sharing via:
1. Policy declaration (stored in `_policy`)
2. Policy compilation to SPARQL CONSTRUCT
3. Export execution returning RDF subgraph
4. Ingestion into target agent's graph with provenance

### 5.0 Sharing policies are ontology-agnostic projections

A sharing policy is a declarative projection with four fields, all referencing IRIs already in
the source data (the policy never modifies the source ontology/data — it projects a read-time
subset):

- `include_types` — types exported in full (all non-bounded properties), edge-bounded.
- `stub_types` — types exported as **stubs** (`rdf:type` + `rdfs:label` only): identity without
  payload/prose.
- `edge_predicates` — relations subject to edge-bounding (object must also be permitted). `None`
  uses the discourse default set; `[]` disables bounding (persisted as `dg:edgeBounding "none"`).
- `exclude_nodes` — node IRIs never exported.

Named profiles instantiate it (`flexo_poc/policy.py`): `DISCOURSE_EVIDENCE_PROFILE` (discourse
evidence sharing, Experiments 1–2) and `ANT_COMPARISON_PROFILE` (the material-semiotics comparison
projection, Experiment 3 — characterizations/networks/translations/perspective in full; actants and
practices as stubs so no actant description prose leaves the instance). The original discourse
behavior is the default, so this generalization is backward-compatible.

### 5.1 Policy Storage

Policies are stored in a separate branch to maintain structural isolation:

```python
def declare_sharing_policy(instance_url: str, token: str,
                           policy_name: str,
                           grantee_instance: str,
                           include_types: List[str],
                           exclude_nodes: List[str] = None) -> str:
    """Store a sharing policy in the policies branch."""
    policy_uri = f"http://alice.example.org/policy/{policy_name}"
    exclude_triples = "\n".join(
        f"    dg:excludesNode <{uri}> ;"
        for uri in (exclude_nodes or [])
    )
    include_triples = "\n".join(
        f"    dg:includesType <{t}> ;"
        for t in include_types
    )

    sparql = f"""
    PREFIX dg: <http://discoursegraphs.io/ontology/>
    PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>

    INSERT DATA {{
        <{policy_uri}> a dg:SharingPolicy ;
            dg:policyName "{policy_name}" ;
            dg:grantee <{grantee_instance}> ;
            dg:sourceGraph <http://alice.example.org/graph/local> ;
{include_triples}
{exclude_triples}
            dg:created "{datetime.utcnow().isoformat()}"^^xsd:dateTime .
    }}
    """
    requests.post(
        f"{instance_url}/orgs/discourse/repos/knowledge/branches/policies/update",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/sparql-update"
        },
        data=sparql
    )
    return policy_uri
```

### 5.2 Policy-Based Export

The export operation compiles the policy into a SPARQL CONSTRUCT query and executes it:

```python
def export_policy(instance_url: str, token: str, policy_name: str) -> str:
    """Export RDF based on a declared policy. Returns Turtle string."""

    # Step 1: Retrieve policy definition
    policy_query = f"""
    PREFIX dg: <http://discoursegraphs.io/ontology/>

    SELECT ?includeType ?excludeNode ?sourceGraph
    WHERE {{
        ?policy dg:policyName "{policy_name}" ;
                dg:sourceGraph ?sourceGraph .
        OPTIONAL {{ ?policy dg:includesType ?includeType }}
        OPTIONAL {{ ?policy dg:excludesNode ?excludeNode }}
    }}
    """
    # Execute against policies branch...

    # Step 2: Build CONSTRUCT query with edge-bounding
    # This implements INV-P1 (excluded nodes absent) and INV-P2 (edge-bounded)
    construct_query = build_edge_bounded_construct(
        include_types=include_types,
        exclude_nodes=exclude_nodes,
        source_graph=source_graph
    )

    # Step 3: Execute CONSTRUCT against main branch
    response = requests.post(
        f"{instance_url}/orgs/discourse/repos/knowledge/branches/main/query",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/sparql-query",
            "Accept": "text/turtle"
        },
        data=construct_query
    )
    return response.text  # Turtle-formatted RDF
```

### 5.3 Edge-Bounded CONSTRUCT Query

The key to policy enforcement is the edge-bounded CONSTRUCT. This query ensures:
- Only nodes matching `includesType` are exported
- Nodes in `excludesNode` are never exported
- Edges are only exported when **both endpoints** are in the permitted set

```sparql
PREFIX dg: <http://discoursegraphs.io/ontology/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX prov: <http://www.w3.org/ns/prov#>

CONSTRUCT {
    ?node ?p ?o .
}
FROM <http://alice.example.org/graph/local>
WHERE {
    # Node must be of included type
    ?node a ?type .
    FILTER(?type IN (dg:Evidence))  # from policy.includesType

    # Node must not be excluded
    FILTER(?node NOT IN (<http://alice.example.org/node/e2-...>))  # from policy.excludesNode

    # Get all properties
    ?node ?p ?o .

    # Edge-bounding: if predicate is discourse relation, object must also be permitted
    FILTER(
        isLiteral(?o) ||
        ?p NOT IN (dg:supports, dg:opposes, dg:informs, dg:basedOn) ||
        EXISTS {
            ?o a ?oType .
            FILTER(?oType IN (dg:Evidence))
            FILTER(?o NOT IN (<http://alice.example.org/node/e2-...>))
        }
    )
}
```

### 5.4 Ingestion with Provenance

When Bob receives RDF from Alice, he ingests it into a dedicated **immutable** branch with provenance triples. The ingested branch is a read-only mirror - Bob cannot modify it. Each share overwrites the previous content entirely.

```python
def ingest(target_instance_url: str, target_token: str,
           source_instance_id: str, exported_turtle: str) -> str:
    """Ingest exported RDF into target instance with provenance."""

    branch_name = f"ingested-{source_instance_id}"

    # Step 1: Ensure ingested branch exists (create if not)
    ensure_branch_exists(target_instance_url, target_token, branch_name)

    # Step 2: Parse exported turtle, add provenance triples
    # For each node in exported data, add:
    #   ?node a dg:IngestedNode .
    #   ?node prov:wasAttributedTo <source_agent_uri> .
    #   ?node dg:ingestedAt "timestamp"^^xsd:dateTime .

    provenance_augmented = add_provenance_triples(
        exported_turtle,
        source_agent_uri=f"http://{source_instance_id}.example.org/agent"
    )

    # Step 3: Load into ingested branch
    requests.put(
        f"{target_instance_url}/orgs/discourse/repos/knowledge/branches/{branch_name}/graph",
        headers={
            "Authorization": f"Bearer {target_token}",
            "Content-Type": "text/turtle"
        },
        data=provenance_augmented
    )

    return f"http://bob.example.org/graph/ingested-{source_instance_id}"
```

---

## 6. Thin Orchestration Layer

The orchestration layer is deliberately minimal - just HTTP coordination between instances.

### 6.1 What the Orchestration Layer Does

1. **Authentication**: Gets JWT tokens for both instances
2. **Transfer**: Moves RDF from source to target (no transformation)
3. **Coordination**: Sequences export -> transfer -> ingest operations
4. **Provenance injection**: Adds source attribution to transferred data
5. **Validation**: Runs pyshacl against fetched graph data (reusing POC shapes)

### 6.2 What the Orchestration Layer Does NOT Do

1. **RDF manipulation**: No parsing/modification beyond provenance injection
2. **Query compilation**: SPARQL generation stays close to Flexo (could move fully to Flexo)
3. **Storage**: All persistence is in Flexo instances

Note: Validation (pyshacl) does happen in the orchestration layer, but this is a thin wrapper that fetches data from Flexo and validates locally.

### 6.3 Orchestration Interface

```python
class PolycentricOrchestrator:
    """Thin coordination layer for polycentric discourse graphs."""

    def __init__(self, instances: dict[str, InstanceConfig]):
        """
        instances = {
            "alice": InstanceConfig(
                layer1_url="http://localhost:8080",
                auth_url="http://localhost:8082",
                username="user01",
                password="password1"
            ),
            "bob": InstanceConfig(
                layer1_url="http://localhost:8180",
                auth_url="http://localhost:8182",
                username="user01",
                password="password1"
            )
        }
        """
        self.instances = instances
        self.tokens = {}

    def authenticate(self, instance_id: str) -> str:
        """Get/refresh token for an instance."""
        config = self.instances[instance_id]
        token = get_token(config.auth_url, config.username, config.password)
        self.tokens[instance_id] = token
        return token

    def share(self,
              from_instance: str,
              to_instance: str,
              policy_name: str) -> str:
        """Execute a sharing operation between instances."""

        # 1. Export from source
        source_url = self.instances[from_instance].layer1_url
        source_token = self.tokens[from_instance]
        exported_rdf = export_policy(source_url, source_token, policy_name)

        # 2. Ingest to target
        target_url = self.instances[to_instance].layer1_url
        target_token = self.tokens[to_instance]
        ingested_graph = ingest(target_url, target_token, from_instance, exported_rdf)

        return ingested_graph
```

---

## 7. Validation Strategy

### 7.1 Chosen Approach: Orchestration-side pyshacl

The validation strategy uses **orchestration-side pyshacl** with the shapes from the original POC. This:
- Reuses existing SHACL shapes unchanged
- Keeps validation semantics identical to POC
- Allows future migration to Flexo-side validation

```python
def verify(instance_url: str, token: str) -> VerificationReport:
    """Validate discourse graph against SHACL shapes."""

    # 1. Fetch current graph state
    response = requests.get(
        f"{instance_url}/orgs/discourse/repos/knowledge/branches/main/graph",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "text/turtle"
        }
    )
    data_graph = Graph().parse(data=response.text, format="turtle")

    # 2. Load shapes (from POC or stored in Flexo ontology branch)
    shapes_graph = load_shapes()

    # 3. Run pyshacl validation
    conforms, results_graph, results_text = validate(
        data_graph,
        shacl_graph=shapes_graph,
        inference='none'
    )

    return VerificationReport(
        conforms=conforms,
        report_text=results_text,
        results_graph=results_graph
    )
```

---

## 8. Complete Sharing Flow Example

### Scenario: Alice shares Evidence with Bob

```
+-----------------------------------------------------------------------------+
|                              Orchestrator                                    |
+-----------------------------------------------------------------------------+
     |                                                              |
     | 1. export_policy("evidence-sharing")                         |
     v                                                              |
+---------------------+                                             |
|  Instance A (Alice) |                                             |
|  -----------------  |                                             |
|  SPARQL CONSTRUCT   |                                             |
|  on main branch     |                                             |
|  -> Returns E1 only |                                             |
|    (E2 excluded)    |                                             |
+---------------------+                                             |
     |                                                              |
     | 2. Turtle RDF (E1 + metadata)                                |
     |                                                              |
     v                                                              |
+-----------------------------------------------------------------+ |
|  Orchestrator: add_provenance_triples()                          | |
|  ------------------------------------------                      | |
|  E1 -> E1 + prov:wasAttributedTo alice:agent                     | |
|       + dg:ingestedAt "2026-06-01T..."                           | |
|       + rdf:type dg:IngestedNode                                 | |
+-----------------------------------------------------------------+ |
     |                                                              |
     | 3. ingest(provenance_augmented_rdf)                          |
     |                                                              |
     v                                                              v
                                            +---------------------+
                                            |  Instance B (Bob)   |
                                            |  -----------------  |
                                            |  PUT to branch      |
                                            |  ingested-alice     |
                                            |  -> E1 with prov.   |
                                            +---------------------+
```

### Resulting State

**Alice (Instance A)**:
```
branches/main:
  GRAPH <alice:graph/local>:
    Q1 (Question), C1 (Claim), E1 (Evidence), E2 (Evidence), D1 (Decision)
    E1 supports C1
    E2 supports C1  # E2 hidden from Bob

branches/policies:
  policy/evidence-sharing:
    includesType: dg:Evidence
    excludesNode: E2
    grantee: bob
```

**Bob (Instance B)**:
```
branches/main:
  GRAPH <bob:graph/local>:
    Q2 (Question), C3 (Claim), D2 (Decision)
    # Bob's own content

branches/ingested-alice:
  E1 (Evidence, IngestedNode)
    prov:wasAttributedTo alice:agent
    dg:ingestedAt "2026-06-01T10:30:00Z"
  # Note: E2 NOT present (policy enforcement worked)
```

**Bob can now**:
- Query E1 from his ingested branch (read-only)
- Reference E1's URI in his own edges (e.g., `D2 eng:justification E1`)
- **Promote** E1's content to a local Assumption in his `main` branch with `prov:wasDerivedFrom` linking back to Alice's original

Note: Bob's `ingested-alice` branch is immutable. To modify or extend shared data, Bob copies it to his local graph with explicit derivation provenance.

---

## 9. Implementation Roadmap

### Phase 1: Foundation
1. Create `flexo-poc/` directory structure
2. Implement authentication helpers
3. Implement basic CRUD operations (add_node, add_edge, query_nodes)
4. Test against running Flexo instances

### Phase 2: Sharing Core
1. Implement policy declaration and storage
2. Implement edge-bounded CONSTRUCT query builder
3. Implement export_policy function
4. Implement ingest with provenance injection

### Phase 3: Orchestration
1. Create PolycentricOrchestrator class
2. Implement share() coordination
3. Add verification (pyshacl integration)

### Phase 4: Demo
1. Port the lunar transfer stage scenario from POC
2. Create demonstration script showing:
   - Alice builds her discourse graph
   - Alice declares sharing policy
   - Alice shares evidence with Bob
   - Bob ingests and verifies provenance
   - Bob uses shared evidence in his own decisions

---

## 10. File Structure

```
distributed-knowledge-processing/
+-- instances/
|   +-- instance-a/          # Alice's Flexo deployment
|   +-- instance-b/          # Bob's Flexo deployment
+-- flexo-poc/
|   +-- __init__.py
|   +-- config.py            # Instance configurations
|   +-- auth.py              # Authentication helpers
|   +-- operations.py        # CRUD operations (add_node, query_nodes, etc.)
|   +-- policy.py            # Policy declaration and export
|   +-- sharing.py           # Ingest with provenance
|   +-- orchestrator.py      # PolycentricOrchestrator
|   +-- validation.py        # SHACL verification
|   +-- ontology/
|   |   +-- dg.ttl           # Base discourse graph ontology
|   |   +-- eng.ttl          # Engineering extension
|   +-- shapes/
|       +-- shapes.ttl       # SHACL constraints
+-- scripts/
|   +-- setup_instances.py   # Initialize orgs/repos/branches
|   +-- demo.py              # Lunar trade study scenario
+-- tests/
    +-- test_operations.py
    +-- test_policy.py
    +-- test_sharing.py
```

---

## 11. Key Differences from Python POC

| Aspect | Python POC | Flexo POC |
|--------|------------|-----------|
| **Storage** | In-memory rdflib | Persistent Fuseki quad store |
| **Query execution** | Python method calls | HTTP + SPARQL |
| **Node creation** | Pydantic model -> triples | SPARQL INSERT DATA |
| **Policy isolation** | Separate Python object | Separate Flexo branch |
| **Edge-bounding** | Python set membership | SPARQL FILTER + EXISTS |
| **Provenance** | Python dict manipulation | SPARQL or orchestration-side |
| **Validation** | pyshacl in-process | pyshacl via orchestration (for now) |
| **Persistence** | None (session-scoped) | Flexo commits + version history |

---

## 12. Design Decisions

The following design decisions were made to keep the POC simple and focused:

### 12.1 Version Control Semantics

**Decision**: Immutable ingested branches

- Ingested branches (`ingested-{source}`) are **read-only mirrors** of what was shared
- Bob cannot modify data in his `ingested-alice` branch
- If Bob wants to use/extend ingested data, he must **copy it to his local branch** (with `prov:wasDerivedFrom`)
- Each `share()` operation overwrites the ingested branch entirely (no commit history)

**Rationale**: Clean separation between "data I received" and "data I own". Prevents confusion about provenance. If Bob modifies something, it's explicitly his version.

### 12.2 Policy Updates

**Decision**: Manual re-share

- Policies are static once declared
- If Alice updates a policy, she must explicitly call `share()` again
- Bob has no automatic notification of policy changes
- Bob's ingested branch reflects the last share, not the current policy state

**Rationale**: Keeps orchestration stateless. Explicit sharing is easier to reason about than automatic sync. For a POC, "Alice decides when to share" is sufficient.

### 12.3 Bidirectional Sharing

**Decision**: Symmetric by design

- Both instances can declare policies and initiate shares
- Alice can share to Bob (`share(from="alice", to="bob", policy="...")`)
- Bob can share to Alice (`share(from="bob", to="alice", policy="...")`)
- Each instance can have multiple `ingested-{source}` branches

**Rationale**: Better demonstrates polycentricity. Both agents are peers, not in a producer/consumer relationship. The design already supports this - no additional work needed.

### 12.4 Validation

**Decision**: Orchestration-side pyshacl

- Validation uses pyshacl in the orchestration layer
- SHACL shapes are loaded from the original POC (or stored in Flexo ontology branch)
- `verify()` fetches the graph via HTTP, validates locally, returns report

**Rationale**: Reuses existing SHACL shapes unchanged. Keeps validation semantics identical to the Python POC. Future iterations could move validation into Flexo.

### 12.5 Ontology Versioning

**Decision**: Ignore for POC

- Both instances are assumed to use the same ontology version
- No version checking or compatibility layer
- Ontology is loaded identically to both instances during setup

**Rationale**: For a POC, we control both instances. Version mismatch is a production concern that adds complexity we don't need to solve now.

---

## 13. Future Considerations

The following are explicitly out of scope for this POC but noted for future work:

1. **Commit history for shares**: Track what was shared when, enable diff between shares
2. **Policy change notifications**: Webhook or polling mechanism for Bob to detect policy updates
3. **Conflict resolution**: What happens if Alice and Bob both modify the same URI?
4. **Flexo-native validation**: Move SHACL into Fuseki for write-time validation
5. **Ontology evolution**: Version negotiation, backward compatibility
6. **Multi-party sharing**: More than two instances, transitive sharing policies
7. **Access control integration**: Use Flexo's native policies to enforce sharing boundaries
