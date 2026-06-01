"""Ingestion with provenance for polycentric sharing.

This module handles receiving exported RDF from another instance
and ingesting it with proper provenance tracking.
"""

from datetime import datetime, timezone

from rdflib import Graph, Namespace, Literal, URIRef
from rdflib.namespace import RDF, XSD

from flexo_poc.config import InstanceConfig, ingested_branch_name
from flexo_poc.operations import (
    ensure_ingested_branch,
    put_graph,
)


# Namespaces
DG = Namespace("http://example.org/dg/1.0/")
PROV = Namespace("http://www.w3.org/ns/prov#")


def add_provenance_triples(
    exported_turtle: str,
    source_agent_uri: str,
) -> str:
    """Add provenance triples to exported RDF.

    For each subject in the exported data, adds:
    - rdf:type dg:IngestedNode
    - prov:wasAttributedTo <source_agent_uri>
    - dg:ingestedAt <timestamp>

    Parameters
    ----------
    exported_turtle : str
        Turtle-formatted RDF data from export.
    source_agent_uri : str
        URI of the source agent.

    Returns
    -------
    str
        Turtle-formatted RDF with provenance triples added.
    """
    # Parse the exported data
    g = Graph()
    g.parse(data=exported_turtle, format="turtle")

    # Find all unique subjects (nodes)
    subjects = set(g.subjects())

    # Add provenance triples for each subject
    timestamp = Literal(
        datetime.now(timezone.utc).isoformat(),
        datatype=XSD.dateTime
    )
    source_agent = URIRef(source_agent_uri)

    for subject in subjects:
        if isinstance(subject, URIRef):
            g.add((subject, RDF.type, DG.IngestedNode))
            g.add((subject, PROV.wasAttributedTo, source_agent))
            g.add((subject, DG.ingestedAt, timestamp))

    # Serialize back to Turtle
    return g.serialize(format="turtle")


def ingest(
    target_config: InstanceConfig,
    target_token: str,
    source_name: str,
    source_agent_uri: str,
    exported_turtle: str,
) -> str:
    """Ingest exported RDF into target instance with provenance.

    The ingested data is stored in an immutable branch named
    'ingested-{source_name}'. Each ingest overwrites the previous content.

    Parameters
    ----------
    target_config : InstanceConfig
        Configuration for the target instance.
    target_token : str
        JWT token for the target instance.
    source_name : str
        Name of the source instance (e.g., 'alice').
    source_agent_uri : str
        URI of the source agent for provenance.
    exported_turtle : str
        Turtle-formatted RDF data from export.

    Returns
    -------
    str
        URI of the ingested graph.
    """
    # Ensure the ingested branch exists
    branch_name = ensure_ingested_branch(target_config, target_token, source_name)

    # Add provenance triples
    provenance_augmented = add_provenance_triples(exported_turtle, source_agent_uri)

    # PUT to the ingested branch (overwrites previous content)
    put_graph(target_config, target_token, provenance_augmented, branch_name)

    return target_config.ingested_graph_uri(source_name)
