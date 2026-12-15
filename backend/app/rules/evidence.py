from app.domain.enums import ImpactType, RelationType
from app.rules.dependency import ImpactDraft, RelationEdge


def rule_001_evidence_context_invalidation(
    invalidated_keys: set[str], edges: list[RelationEdge]
) -> list[ImpactDraft]:
    """Evidence valid_under X when X changes or is superseded => EVIDENCE_STALE."""
    impacts: list[ImpactDraft] = []
    for edge in edges:
        if edge.relation_type != RelationType.VALID_UNDER.value:
            continue
        if edge.target_key not in invalidated_keys:
            continue
        impacts.append(
            ImpactDraft(
                source_entity_key=edge.target_key,
                affected_entity_key=edge.source_key,
                impact_type=ImpactType.EVIDENCE_STALE,
                reasoning_path=[
                    edge.source_key,
                    RelationType.VALID_UNDER.value,
                    edge.target_key,
                ],
                explanation=(
                    f"{edge.source_key} is valid_under {edge.target_key}, which is "
                    f"materially changed or superseded; therefore {edge.source_key} "
                    f"evidence is stale."
                ),
            )
        )
    return impacts
