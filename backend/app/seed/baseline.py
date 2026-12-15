from dataclasses import dataclass, field

from app.domain.enums import EntityType, RelationType


@dataclass(frozen=True)
class SeedEntity:
    entity_key: str
    entity_type: EntityType
    title: str
    canonical_text: str
    attributes: dict = field(default_factory=dict)


@dataclass(frozen=True)
class SeedRelation:
    source_key: str
    relation_type: RelationType
    target_key: str


SEED_ENTITIES: list[SeedEntity] = [
    SeedEntity(
        entity_key="G-01",
        entity_type=EntityType.GOAL,
        title="Automate document extraction",
        canonical_text=(
            "Automatically transform supported business documents into structured "
            "data with acceptable quality, latency, cost and compliance."
        ),
    ),
    SeedEntity(
        entity_key="SE-PIPELINE-01",
        entity_type=EntityType.SYSTEM_ELEMENT,
        title="Extraction Pipeline",
        canonical_text="Extraction Pipeline",
        attributes={"element_type": "service"},
    ),
    SeedEntity(
        entity_key="SE-RESULT-01",
        entity_type=EntityType.SYSTEM_ELEMENT,
        title="Structured Result",
        canonical_text="Structured Result",
        attributes={"element_type": "data_product", "schema": "ExtractionSchemaV3"},
    ),
    SeedEntity(
        entity_key="SE-MODEL-A-01",
        entity_type=EntityType.SYSTEM_ELEMENT,
        title="Model-A",
        canonical_text="Model-A",
        attributes={
            "element_type": "model_service",
            "hosting": "internal",
            "processing_region": "India",
            "handles_confidential_documents": True,
        },
    ),
    SeedEntity(
        entity_key="R-ACCURACY-01",
        entity_type=EntityType.REQUIREMENT,
        title="Field-level extraction accuracy",
        canonical_text=(
            "Field-level extraction accuracy shall be at least 95% on the approved "
            "evaluation dataset."
        ),
        attributes={
            "requirement_type": "performance",
            "subject": "SE-PIPELINE-01",
            "metric": "field_accuracy",
            "operator": ">=",
            "threshold": 0.95,
            "context": "EvaluationDatasetV1",
        },
    ),
    SeedEntity(
        entity_key="R-LATENCY-01",
        entity_type=EntityType.REQUIREMENT,
        title="P90 document-processing latency",
        canonical_text=(
            "P90 document-processing latency shall remain below five seconds under "
            "the nominal document profile."
        ),
        attributes={
            "requirement_type": "performance",
            "subject": "SE-PIPELINE-01",
            "metric": "p90_processing_latency",
            "operator": "<",
            "threshold": 5,
            "unit": "seconds",
            "context": "NominalDocumentProfile",
        },
    ),
    SeedEntity(
        entity_key="R-SCHEMA-01",
        entity_type=EntityType.REQUIREMENT,
        title="Schema conformance",
        canonical_text="Structured extraction output shall conform to ExtractionSchemaV3.",
        attributes={
            "requirement_type": "functional",
            "subject": "SE-RESULT-01",
            "constraint": "conforms_to",
            "value": "ExtractionSchemaV3",
        },
    ),
    SeedEntity(
        entity_key="C-RESIDENCY-01",
        entity_type=EntityType.CONSTRAINT,
        title="Data residency",
        canonical_text="Confidential source documents must be processed within India.",
        attributes={
            "constraint_type": "data_residency",
            "data_classification": "confidential",
            "data_scope": ["source_document"],
            "approved_processing_regions": ["India"],
        },
    ),
    SeedEntity(
        entity_key="C-COST-01",
        entity_type=EntityType.CONSTRAINT,
        title="Processing cost",
        canonical_text=(
            "Average document-processing cost shall not exceed ₹2 per document under "
            "the nominal document profile."
        ),
        attributes={
            "constraint_type": "performance",
            "subject": "SE-PIPELINE-01",
            "metric": "average_processing_cost",
            "operator": "<=",
            "threshold": 2,
            "unit": "INR/document",
            "context": "NominalDocumentProfile",
        },
    ),
    SeedEntity(
        entity_key="A-DOCSIZE-01",
        entity_type=EntityType.ASSUMPTION,
        title="Nominal document size",
        canonical_text="At least 90% of expected documents contain ten pages or fewer.",
        attributes={
            "assumption_type": "workload_profile",
            "percentile": 0.90,
            "max_pages": 10,
        },
    ),
    SeedEntity(
        entity_key="D-MODEL-01",
        entity_type=EntityType.DESIGN_DECISION,
        title="Use Model-A",
        canonical_text="Use internally hosted Model-A as the extraction model.",
        attributes={
            "decision_type": "model_selection",
            "selected_element": "SE-MODEL-A-01",
        },
    ),
    SeedEntity(
        entity_key="D-CHUNKING-01",
        entity_type=EntityType.DESIGN_DECISION,
        title="Direct processing",
        canonical_text=(
            "Documents within the nominal document profile are processed without "
            "multi-stage chunk orchestration."
        ),
        attributes={
            "decision_type": "processing_strategy",
            "strategy": "direct_processing",
        },
    ),
    SeedEntity(
        entity_key="EV-ACCURACY-01",
        entity_type=EntityType.EVIDENCE,
        title="Accuracy evaluation",
        canonical_text=(
            "Evaluation run on Model-A achieved 96.4% field-level accuracy on "
            "EvaluationDatasetV1."
        ),
        attributes={
            "evidence_type": "evaluation_result",
            "metric": "field_accuracy",
            "observed_value": 0.964,
            "evaluation_dataset": "EvaluationDatasetV1",
        },
    ),
    SeedEntity(
        entity_key="EV-LATENCY-01",
        entity_type=EntityType.EVIDENCE,
        title="Latency load test",
        canonical_text=(
            "Load testing produced P90 processing latency of 3.8 seconds under the "
            "nominal document profile using Model-A."
        ),
        attributes={
            "evidence_type": "load_test",
            "metric": "p90_processing_latency",
            "observed_value": 3.8,
            "unit": "seconds",
        },
    ),
    SeedEntity(
        entity_key="EV-COST-01",
        entity_type=EntityType.EVIDENCE,
        title="Cost evaluation",
        canonical_text=(
            "Cost evaluation produced an average processing cost of ₹1.47 per document "
            "under the nominal document profile using Model-A."
        ),
        attributes={
            "evidence_type": "cost_evaluation",
            "metric": "average_processing_cost",
            "observed_value": 1.47,
            "unit": "INR/document",
        },
    ),
]


SEED_RELATIONS: list[SeedRelation] = [
    SeedRelation("R-ACCURACY-01", RelationType.REFINES, "G-01"),
    SeedRelation("R-LATENCY-01", RelationType.REFINES, "G-01"),
    SeedRelation("R-SCHEMA-01", RelationType.REFINES, "G-01"),
    SeedRelation("R-ACCURACY-01", RelationType.ALLOCATED_TO, "SE-PIPELINE-01"),
    SeedRelation("R-LATENCY-01", RelationType.ALLOCATED_TO, "SE-PIPELINE-01"),
    SeedRelation("R-SCHEMA-01", RelationType.ALLOCATED_TO, "SE-RESULT-01"),
    SeedRelation("C-COST-01", RelationType.CONSTRAINS, "SE-PIPELINE-01"),
    SeedRelation("C-RESIDENCY-01", RelationType.CONSTRAINS, "SE-PIPELINE-01"),
    SeedRelation("R-LATENCY-01", RelationType.DEPENDS_ON, "A-DOCSIZE-01"),
    SeedRelation("C-COST-01", RelationType.DEPENDS_ON, "A-DOCSIZE-01"),
    SeedRelation("D-CHUNKING-01", RelationType.DEPENDS_ON, "A-DOCSIZE-01"),
    SeedRelation("D-MODEL-01", RelationType.IMPLEMENTED_BY, "SE-MODEL-A-01"),
    SeedRelation("D-MODEL-01", RelationType.JUSTIFIED_BY, "C-RESIDENCY-01"),
    SeedRelation("D-CHUNKING-01", RelationType.ALLOCATED_TO, "SE-PIPELINE-01"),
    SeedRelation("SE-MODEL-A-01", RelationType.PART_OF, "SE-PIPELINE-01"),
    SeedRelation("R-ACCURACY-01", RelationType.SUPPORTED_BY, "EV-ACCURACY-01"),
    SeedRelation("R-LATENCY-01", RelationType.SUPPORTED_BY, "EV-LATENCY-01"),
    SeedRelation("C-COST-01", RelationType.SUPPORTED_BY, "EV-COST-01"),
    SeedRelation("EV-ACCURACY-01", RelationType.VALID_UNDER, "D-MODEL-01"),
    SeedRelation("EV-LATENCY-01", RelationType.VALID_UNDER, "A-DOCSIZE-01"),
    SeedRelation("EV-LATENCY-01", RelationType.VALID_UNDER, "D-MODEL-01"),
    SeedRelation("EV-COST-01", RelationType.VALID_UNDER, "A-DOCSIZE-01"),
    SeedRelation("EV-COST-01", RelationType.VALID_UNDER, "D-MODEL-01"),
]


def relation_key(source_key: str, relation_type: RelationType | str, target_key: str) -> str:
    return f"{source_key}__{relation_type}__{target_key}"
