"""SHACL validation for discourse graphs.

This module implements orchestration-side pyshacl validation,
reusing the SHACL shapes from the original POC.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from rdflib import Graph
from pyshacl import validate

from flexo_poc.config import (
    InstanceConfig,
    MAIN_BRANCH,
    DG_ONTOLOGY_PATH,
    ENG_ONTOLOGY_PATH,
    SHAPES_PATH,
)
from flexo_poc.operations import get_graph


@dataclass
class VerificationReport:
    """Result of SHACL validation."""

    conforms: bool
    """True if the graph conforms to all shapes."""

    report_text: str
    """Human-readable validation report."""

    results_graph: Graph
    """SHACL validation results as RDF graph."""

    @property
    def status(self) -> str:
        """Short status string."""
        return "CONFORMS" if self.conforms else "VIOLATIONS FOUND"


def load_ontology() -> Graph:
    """Load the combined dg: + eng: ontology.

    Returns
    -------
    Graph
        Combined ontology graph.
    """
    g = Graph()
    g.parse(DG_ONTOLOGY_PATH, format="turtle")
    g.parse(ENG_ONTOLOGY_PATH, format="turtle")
    return g


def load_shapes() -> Graph:
    """Load the SHACL shapes.

    Returns
    -------
    Graph
        SHACL shapes graph.
    """
    g = Graph()
    g.parse(SHAPES_PATH, format="turtle")
    return g


def verify(
    config: InstanceConfig,
    token: str,
    branch: str = MAIN_BRANCH,
    include_ingested: Optional[list[str]] = None,
) -> VerificationReport:
    """Validate a discourse graph against SHACL shapes.

    Parameters
    ----------
    config : InstanceConfig
        Instance configuration.
    token : str
        JWT auth token.
    branch : str
        Branch to validate (default: main).
    include_ingested : list[str], optional
        List of source names whose ingested branches should also be validated.

    Returns
    -------
    VerificationReport
        Validation results.
    """
    # Fetch the main graph
    turtle_data = get_graph(config, token, branch)
    data_graph = Graph()
    data_graph.parse(data=turtle_data, format="turtle")

    # Optionally include ingested branches
    if include_ingested:
        for source_name in include_ingested:
            ingested_branch = f"ingested-{source_name}"
            try:
                ingested_data = get_graph(config, token, ingested_branch)
                data_graph.parse(data=ingested_data, format="turtle")
            except Exception:
                pass  # Branch may not exist

    # Load ontology and shapes
    ont_graph = load_ontology()
    shapes_graph = load_shapes()

    # Run pyshacl validation
    # inference='rdfs' enables subclass inheritance for shapes
    conforms, results_graph, results_text = validate(
        data_graph,
        shacl_graph=shapes_graph,
        ont_graph=ont_graph,
        inference="rdfs",
        abort_on_first=False,
    )

    return VerificationReport(
        conforms=conforms,
        report_text=results_text,
        results_graph=results_graph,
    )


def verify_graph_data(
    turtle_data: str,
) -> VerificationReport:
    """Validate Turtle data directly (without fetching from Flexo).

    Useful for validating exported data before ingestion.

    Parameters
    ----------
    turtle_data : str
        Turtle-formatted RDF data.

    Returns
    -------
    VerificationReport
        Validation results.
    """
    data_graph = Graph()
    data_graph.parse(data=turtle_data, format="turtle")

    ont_graph = load_ontology()
    shapes_graph = load_shapes()

    conforms, results_graph, results_text = validate(
        data_graph,
        shacl_graph=shapes_graph,
        ont_graph=ont_graph,
        inference="rdfs",
        abort_on_first=False,
    )

    return VerificationReport(
        conforms=conforms,
        report_text=results_text,
        results_graph=results_graph,
    )
