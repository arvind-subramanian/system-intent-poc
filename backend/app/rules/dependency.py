from dataclasses import dataclass

from app.domain.enums import ImpactType, RelationType


@dataclass(frozen=True)
class ImpactDraft:
    source_entity_key: str
    affected_entity_key: str
    impact_type: ImpactType
    reasoning_path: list[str]
    explanation: str
    deterministic: bool = True


@dataclass(frozen=True)
class RelationEdge:
    source_key: str
    relation_type: str
    target_key: str


def rule_002_dependency_impact(
    changed_keys: set[str], edges: list[RelationEdge]
) -> list[ImpactDraft]:
    """AnyEntity depends_on ChangedEntity => REVIEW_REQUIRED on AnyEntity."""
    impacts: list[ImpactDraft] = []
    for edge in edges:
        if edge.relation_type != RelationType.DEPENDS_ON.value:
            continue
        if edge.target_key not in changed_keys:
            continue
        impacts.append(
            ImpactDraft(
                source_entity_key=edge.target_key,
                affected_entity_key=edge.source_key,
                impact_type=ImpactType.REVIEW_REQUIRED,
                reasoning_path=[
                    edge.source_key,
                    RelationType.DEPENDS_ON.value,
                    edge.target_key,
                ],
                explanation=(
                    f"{edge.source_key} depends_on {edge.target_key}, which is "
                    f"materially changed; therefore {edge.source_key} requires review."
                ),
            )
        )
    return impacts
