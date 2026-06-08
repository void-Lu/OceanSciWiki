from __future__ import annotations

from enum import Enum
from pathlib import Path


class EntityType(str, Enum):
    PAPER = "paper"
    DATASET = "dataset"
    CONCEPT = "concept"
    REGION = "region"
    VARIABLE = "variable"
    METHOD = "method"
    INSTRUMENT = "instrument"
    SPECIES = "species"
    PROJECT = "project"
    REVIEW = "review"
    GENERATED = "generated"


ENTITY_DIRS: dict[str, str] = {
    EntityType.PAPER.value: "wiki/01_Papers",
    EntityType.DATASET.value: "wiki/02_Datasets",
    EntityType.CONCEPT.value: "wiki/03_Concepts",
    EntityType.REGION.value: "wiki/04_Regions",
    EntityType.VARIABLE.value: "wiki/05_Variables",
    EntityType.METHOD.value: "wiki/06_Methods",
    EntityType.INSTRUMENT.value: "wiki/07_Instruments",
    EntityType.SPECIES.value: "wiki/08_Species",
    EntityType.PROJECT.value: "wiki/09_Projects",
    EntityType.REVIEW.value: "wiki/10_Reviews",
    EntityType.GENERATED.value: "wiki/11_Generated",
}

ENTITY_FIELD_TO_TYPE: dict[str, str] = {
    "papers": EntityType.PAPER.value,
    "datasets": EntityType.DATASET.value,
    "concepts": EntityType.CONCEPT.value,
    "regions": EntityType.REGION.value,
    "variables": EntityType.VARIABLE.value,
    "methods": EntityType.METHOD.value,
    "instruments": EntityType.INSTRUMENT.value,
    "species": EntityType.SPECIES.value,
    "projects": EntityType.PROJECT.value,
    "reviews": EntityType.REVIEW.value,
}

FIELD_TO_EDGE_TYPE: dict[str, str] = {
    "papers": "mentions_paper",
    "datasets": "uses_dataset",
    "concepts": "mentions_concept",
    "regions": "studies_region",
    "variables": "measures_variable",
    "methods": "uses_method",
    "instruments": "uses_instrument",
    "species": "studies_species",
    "projects": "linked_project",
    "reviews": "linked_review",
}

VALID_EDGE_TYPES = {
    "mentions",
    "mentions_paper",
    "mentions_concept",
    "uses_dataset",
    "studies_region",
    "measures_variable",
    "uses_method",
    "uses_instrument",
    "studies_species",
    "related_to",
    "supports",
    "contradicts",
    "derived_from",
    "linked_project",
    "linked_review",
    "tested_by",
    "evaluates",
    "invalidates",
    "reports_on",
    "plans",
    "cites",
}

SYMMETRIC_EDGE_TYPES = {"related_to"}
CONFIDENCE_VALUES = {"low", "medium", "high"}

SCHEMA_RELATIVE_PATH = Path("wiki/99_Templates/Schemas/ocean-note.schema.json")
KNOWLEDGE_GRAPH_RELATIVE_DIR = Path("wiki/11_Generated/KnowledgeGraph")

WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
