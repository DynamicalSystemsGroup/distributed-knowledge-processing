"""Polycentric Orchestrator: thin coordination layer for discourse graph sharing.

This module provides the main interface for:
- Managing authentication across instances
- Coordinating sharing operations between instances
- Setting up instances with required structure
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from flexo_poc.config import (
    InstanceConfig,
    ALICE_CONFIG,
    BOB_CONFIG,
    DG_ONTOLOGY_PATH,
    ENG_ONTOLOGY_PATH,
)
from flexo_poc.auth import get_token
from flexo_poc.operations import (
    setup_instance,
    load_ontology,
    add_node,
    add_edge,
    add_literal,
    query_nodes,
    get_graph,
)
from flexo_poc.policy import (
    declare_sharing_policy,
    export_policy,
    get_policy,
)
from flexo_poc.sharing import ingest
from flexo_poc.validation import verify, VerificationReport


@dataclass
class PolycentricOrchestrator:
    """Thin coordination layer for polycentric discourse graphs.

    This orchestrator manages two or more independent Flexo MMS instances,
    providing a unified interface for:
    - Authentication
    - Instance setup
    - Sharing operations
    - Validation

    Example
    -------
    >>> orchestrator = PolycentricOrchestrator()
    >>> orchestrator.authenticate_all()
    >>> orchestrator.setup_all()
    >>> # Alice adds nodes...
    >>> orchestrator.share("alice", "bob", "evidence-sharing")
    """

    instances: dict[str, InstanceConfig] = field(default_factory=dict)
    """Map of instance name to configuration."""

    tokens: dict[str, str] = field(default_factory=dict)
    """Map of instance name to current JWT token."""

    def __post_init__(self):
        """Set up default instances if none provided."""
        if not self.instances:
            self.instances = {
                "alice": ALICE_CONFIG,
                "bob": BOB_CONFIG,
            }

    def authenticate(self, instance_name: str) -> str:
        """Get/refresh token for an instance.

        Parameters
        ----------
        instance_name : str
            Name of the instance (e.g., 'alice', 'bob').

        Returns
        -------
        str
            JWT token.
        """
        config = self.instances[instance_name]
        token = get_token(config)
        self.tokens[instance_name] = token
        return token

    def authenticate_all(self) -> None:
        """Authenticate to all configured instances."""
        for name in self.instances:
            self.authenticate(name)

    def _get_config_and_token(self, instance_name: str) -> tuple[InstanceConfig, str]:
        """Get config and token for an instance, authenticating if needed."""
        config = self.instances[instance_name]
        if instance_name not in self.tokens:
            self.authenticate(instance_name)
        return config, self.tokens[instance_name]

    def setup(self, instance_name: str) -> None:
        """Set up org/repo/branch structure for an instance.

        Parameters
        ----------
        instance_name : str
            Name of the instance to set up.
        """
        config, token = self._get_config_and_token(instance_name)
        setup_instance(config, token)

        # Load ontologies
        ontology_turtle = ""
        ontology_turtle += DG_ONTOLOGY_PATH.read_text()
        ontology_turtle += "\n"
        ontology_turtle += ENG_ONTOLOGY_PATH.read_text()
        load_ontology(config, token, ontology_turtle)

    def setup_all(self) -> None:
        """Set up all configured instances."""
        for name in self.instances:
            self.setup(name)

    # -------------------------------------------------------------------------
    # Node operations (delegated to operations module)
    # -------------------------------------------------------------------------

    def add_node(
        self,
        instance_name: str,
        node_type: str,
        label: str,
        content: str,
        node_id: Optional[str] = None,
    ) -> str:
        """Add a discourse node to an instance.

        Parameters
        ----------
        instance_name : str
            Name of the instance.
        node_type : str
            Type of node ('Question', 'Claim', 'Evidence', 'Decision', etc.).
        label : str
            Short label for the node.
        content : str
            Full content of the node.
        node_id : str, optional
            Custom node ID.

        Returns
        -------
        str
            URI of the created node.
        """
        config, token = self._get_config_and_token(instance_name)
        return add_node(config, token, node_type, label, content, node_id)

    def add_edge(
        self,
        instance_name: str,
        subject_uri: str,
        predicate: str,
        object_uri: str,
    ) -> None:
        """Add an edge between nodes.

        Parameters
        ----------
        instance_name : str
            Name of the instance.
        subject_uri : str
            URI of the subject node.
        predicate : str
            Predicate (e.g., 'dg:supports', 'eng:decision').
        object_uri : str
            URI of the object node.
        """
        config, token = self._get_config_and_token(instance_name)
        add_edge(config, token, subject_uri, predicate, object_uri)

    def add_literal(
        self,
        instance_name: str,
        subject_uri: str,
        predicate: str,
        value: str,
        datatype: str = "xsd:string",
    ) -> None:
        """Add a literal property to a node.

        Parameters
        ----------
        instance_name : str
            Name of the instance.
        subject_uri : str
            URI of the subject node.
        predicate : str
            Predicate (e.g., 'eng:decisionStatus').
        value : str
            Literal value.
        datatype : str
            XSD datatype.
        """
        config, token = self._get_config_and_token(instance_name)
        add_literal(config, token, subject_uri, predicate, value, datatype)

    def query_nodes(
        self,
        instance_name: str,
        node_type: Optional[str] = None,
    ) -> list[dict]:
        """Query nodes from an instance.

        Parameters
        ----------
        instance_name : str
            Name of the instance.
        node_type : str, optional
            Filter by node type.

        Returns
        -------
        list[dict]
            List of node bindings.
        """
        config, token = self._get_config_and_token(instance_name)
        return query_nodes(config, token, node_type)

    def get_graph(
        self,
        instance_name: str,
        branch: str = "main",
    ) -> str:
        """Get graph data from an instance.

        Parameters
        ----------
        instance_name : str
            Name of the instance.
        branch : str
            Branch to fetch.

        Returns
        -------
        str
            Turtle-formatted graph data.
        """
        config, token = self._get_config_and_token(instance_name)
        return get_graph(config, token, branch)

    # -------------------------------------------------------------------------
    # Policy operations
    # -------------------------------------------------------------------------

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
        """Declare a sharing policy.

        Parameters
        ----------
        instance_name : str
            Name of the instance declaring the policy.
        policy_name : str
            Name for the policy.
        grantee_name : str
            Name of the grantee instance.
        include_types : list[str]
            RDF types to export in full.
        exclude_nodes : list[str], optional
            Node URIs to exclude.
        edge_predicates : list[str], optional
            Relations subject to edge-bounding. None => discourse default; [] => disabled.
        stub_types : list[str], optional
            Types to export as stubs (rdf:type + rdfs:label only).

        Returns
        -------
        str
            URI of the created policy.
        """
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

    def get_policy(
        self,
        instance_name: str,
        policy_name: str,
    ) -> dict:
        """Get a policy definition.

        Parameters
        ----------
        instance_name : str
            Name of the instance.
        policy_name : str
            Name of the policy.

        Returns
        -------
        dict
            Policy definition.
        """
        config, token = self._get_config_and_token(instance_name)
        return get_policy(config, token, policy_name)

    # -------------------------------------------------------------------------
    # Sharing operations
    # -------------------------------------------------------------------------

    def share(
        self,
        from_instance: str,
        to_instance: str,
        policy_name: str,
    ) -> tuple[str, str]:
        """Execute a sharing operation between instances.

        This is the core polycentric operation:
        1. Export from source based on policy
        2. Add provenance triples
        3. Ingest into target's ingested branch

        Parameters
        ----------
        from_instance : str
            Name of the source instance.
        to_instance : str
            Name of the target instance.
        policy_name : str
            Name of the policy to execute.

        Returns
        -------
        tuple[str, str]
            (ingested_graph_uri, sparql_query) - the ingested graph URI
            and the SPARQL query used for export.
        """
        source_config, source_token = self._get_config_and_token(from_instance)
        target_config, target_token = self._get_config_and_token(to_instance)

        # Export from source
        exported_rdf, sparql_query = export_policy(source_config, source_token, policy_name)

        # Ingest to target
        ingested_uri = ingest(
            target_config,
            target_token,
            from_instance,
            source_config.agent_uri,
            exported_rdf,
        )

        return ingested_uri, sparql_query

    # -------------------------------------------------------------------------
    # Validation
    # -------------------------------------------------------------------------

    def verify(
        self,
        instance_name: str,
        include_ingested: Optional[list[str]] = None,
    ) -> VerificationReport:
        """Validate an instance's discourse graph.

        Parameters
        ----------
        instance_name : str
            Name of the instance.
        include_ingested : list[str], optional
            Source names whose ingested branches should also be validated.

        Returns
        -------
        VerificationReport
            Validation results.
        """
        config, token = self._get_config_and_token(instance_name)
        return verify(config, token, include_ingested=include_ingested)
