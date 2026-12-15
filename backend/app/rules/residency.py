from dataclasses import dataclass

from app.domain.enums import ValidationOutcome, ValidationSeverity
from app.domain.models import ChangeOperation, IntentEntity


@dataclass(frozen=True)
class ValidationDraft:
    rule_id: str
    code: str
    outcome: ValidationOutcome
    severity: ValidationSeverity
    message: str
    affected_entity_keys: list[str]


def rule_003_data_residency(
    entities: dict[str, IntentEntity],
) -> ValidationDraft:
    residency = entities.get("C-RESIDENCY-01")
    approved_regions: list[str] = []
    if residency is not None:
        approved_regions = list(
            (residency.attributes or {}).get("approved_processing_regions", [])
        )

    violations: list[str] = []
    for key, entity in entities.items():
        attrs = entity.attributes or {}
        if attrs.get("element_type") != "model_service":
            continue
        if not attrs.get("handles_confidential_documents"):
            continue
        region = attrs.get("processing_region")
        if region and region not in approved_regions:
            violations.append(key)

    if violations:
        return ValidationDraft(
            rule_id="RULE-003",
            code="DATA_RESIDENCY_VIOLATION",
            outcome=ValidationOutcome.FAIL,
            severity=ValidationSeverity.ERROR,
            message=(
                "Confidential documents must be processed within approved regions "
                f"({', '.join(approved_regions) or 'none configured'}). "
                f"Candidate model service(s) violate residency: "
                f"{', '.join(sorted(violations))}."
            ),
            affected_entity_keys=sorted(violations),
        )

    return ValidationDraft(
        rule_id="RULE-003",
        code="DATA_RESIDENCY_OK",
        outcome=ValidationOutcome.PASS,
        severity=ValidationSeverity.INFO,
        message="All candidate model services satisfy data residency constraints.",
        affected_entity_keys=[],
    )
