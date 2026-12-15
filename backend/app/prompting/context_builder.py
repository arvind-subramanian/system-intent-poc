"""Build PromptBuildContext from accepted System Intent."""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import EntityType, ProposalStatus, RelationType
from app.domain.models import ChangeProposal, IntentEntity, IntentRelation, SystemIntentBaseline
from app.prompting.baseline_diff import BaselineDelta, diff_baselines
from app.prompting.fingerprints import entity_fingerprint, relation_fingerprint
from app.repositories import baselines as baseline_repo
from app.repositories import intent as intent_repo

SCOPE_SYSTEM = "SYSTEM"
SCOPE_SYSTEM_ELEMENT = "SYSTEM_ELEMENT"
MODE_CURRENT = "CURRENT_STATE"
MODE_DELTA = "DELTA_UPDATE"

NEIGHBORHOOD_RELATIONS = {
    RelationType.ALLOCATED_TO.value,
    RelationType.CONSTRAINS.value,
    RelationType.IMPLEMENTED_BY.value,
    RelationType.PART_OF.value,
    RelationType.DEPENDS_ON.value,
    RelationType.SUPPORTED_BY.value,
    RelationType.VALID_UNDER.value,
    RelationType.REFINES.value,
}


@dataclass
class PromptBuildContext:
    baseline: SystemIntentBaseline
    scope_type: str
    scope_entity_key: str | None
    prompt_mode: str
    task_text: str | None
    target_entity: IntentEntity | None
    entities: list[IntentEntity]
    relations: list[IntentRelation]
    id_to_key: dict[int, str]
    baseline_delta: BaselineDelta | None = None
    impacts: list[dict] = field(default_factory=list)
    validations: list[dict] = field(default_factory=list)

    def entities_by_type(self, entity_type: str) -> list[IntentEntity]:
        return [e for e in self.entities if e.entity_type == entity_type]

    def source_fingerprints(self) -> list[tuple[str, str, str]]:
        """Return (source_type, source_key, fingerprint)."""
        refs: list[tuple[str, str, str]] = []
        for entity in self.entities:
            refs.append(("ENTITY", entity.entity_key, entity_fingerprint(entity)))
        for relation in self.relations:
            source = self.id_to_key[relation.source_entity_id]
            target = self.id_to_key[relation.target_entity_id]
            refs.append(
                (
                    "RELATION",
                    relation.relation_key,
                    relation_fingerprint(
                        relation, source_key=source, target_key=target
                    ),
                )
            )
        return refs


def _relation_view(
    relations: list[IntentRelation], id_to_key: dict[int, str]
) -> list[tuple[IntentRelation, str, str]]:
    return [
        (rel, id_to_key[rel.source_entity_id], id_to_key[rel.target_entity_id])
        for rel in relations
    ]


def _element_neighborhood_keys(
    target_key: str,
    entities: dict[str, IntentEntity],
    relations: list[tuple[IntentRelation, str, str]],
) -> set[str]:
    included = {target_key}
    # Direct allocations / constraints / decisions / structure
    for _rel, source, target in relations:
        rtype = _rel.relation_type
        if rtype == RelationType.ALLOCATED_TO.value and target == target_key:
            included.add(source)
        if rtype == RelationType.CONSTRAINS.value and target == target_key:
            included.add(source)
        if rtype == RelationType.IMPLEMENTED_BY.value and target == target_key:
            included.add(source)
        if rtype == RelationType.ALLOCATED_TO.value and source == target_key:
            # decision allocated_to element already covered when source is decision
            included.add(source)
        if rtype == RelationType.PART_OF.value and source == target_key:
            included.add(target)
        if rtype == RelationType.PART_OF.value and target == target_key:
            included.add(source)

    # Assumptions under depends_on from included req/constraint/design
    for _rel, source, target in relations:
        if _rel.relation_type != RelationType.DEPENDS_ON.value:
            continue
        if source in included:
            entity = entities.get(target)
            if entity and entity.entity_type == EntityType.ASSUMPTION.value:
                included.add(target)

    # Evidence via supported_by / valid_under
    for _rel, source, target in relations:
        if _rel.relation_type == RelationType.SUPPORTED_BY.value and source in included:
            included.add(target)
        if _rel.relation_type == RelationType.VALID_UNDER.value and source in included:
            included.add(target)
        if _rel.relation_type == RelationType.VALID_UNDER.value and target in included:
            # evidence valid_under assumption already in set via depends_on path
            if entities.get(source) and entities[source].entity_type == EntityType.EVIDENCE.value:
                included.add(source)

    # Goals refined by included requirements
    for _rel, source, target in relations:
        if _rel.relation_type == RelationType.REFINES.value and source in included:
            included.add(target)

    return included


def _filter_delta_strict(delta: BaselineDelta, keys: set[str]) -> BaselineDelta:
    entity_changes = [c for c in delta.entity_changes if c.entity_key in keys]
    relation_changes = []
    for c in delta.relation_changes:
        snap = c.after or c.before or {}
        source = snap.get("source_entity_key")
        target = snap.get("target_entity_key")
        if (source in keys) or (target in keys):
            relation_changes.append(c)
    return BaselineDelta(
        from_baseline_id=delta.from_baseline_id,
        from_version=delta.from_version,
        to_baseline_id=delta.to_baseline_id,
        to_version=delta.to_version,
        entity_changes=entity_changes,
        relation_changes=relation_changes,
    )


def _proposal_for_baseline(
    session: Session, baseline: SystemIntentBaseline
) -> ChangeProposal | None:
    """Proposal accepted against parent that produced this baseline."""
    if baseline.parent_baseline_id is None:
        return None
    return session.scalar(
        select(ChangeProposal)
        .where(
            ChangeProposal.baseline_id == baseline.parent_baseline_id,
            ChangeProposal.status == ProposalStatus.ACCEPTED.value,
        )
        .order_by(ChangeProposal.id.desc())
    )


def build_prompt_context(
    session: Session,
    *,
    scope_type: str,
    scope_entity_key: str | None,
    prompt_mode: str,
    task_text: str | None = None,
) -> PromptBuildContext:
    baseline = baseline_repo.get_current_baseline(session)
    if baseline is None:
        raise ValueError("No CURRENT baseline")

    if scope_type not in {SCOPE_SYSTEM, SCOPE_SYSTEM_ELEMENT}:
        raise ValueError(f"Unsupported scope_type: {scope_type}")
    if prompt_mode not in {MODE_CURRENT, MODE_DELTA}:
        raise ValueError(f"Unsupported prompt_mode: {prompt_mode}")
    if scope_type == SCOPE_SYSTEM_ELEMENT and not scope_entity_key:
        raise ValueError("scope_entity_key required for SYSTEM_ELEMENT")

    all_entities = intent_repo.list_entities_for_baseline(session, baseline.id)
    all_relations = intent_repo.list_relations_for_baseline(session, baseline.id)
    entities_by_key = {e.entity_key: e for e in all_entities}
    id_to_key = {e.id: e.entity_key for e in all_entities}
    rel_view = _relation_view(all_relations, id_to_key)

    target_entity: IntentEntity | None = None
    if scope_type == SCOPE_SYSTEM:
        selected_entities = all_entities
        selected_relations = all_relations
        neighborhood_keys: set[str] | None = None
    else:
        target_entity = entities_by_key.get(scope_entity_key or "")
        if target_entity is None:
            raise ValueError(f"Unknown SystemElement: {scope_entity_key}")
        if target_entity.entity_type != EntityType.SYSTEM_ELEMENT.value:
            raise ValueError(
                f"{scope_entity_key} is {target_entity.entity_type}, not SystemElement"
            )
        neighborhood_keys = _element_neighborhood_keys(
            target_entity.entity_key, entities_by_key, rel_view
        )
        selected_entities = [
            e for e in all_entities if e.entity_key in neighborhood_keys
        ]
        selected_relations = [
            rel
            for rel, source, target in rel_view
            if rel.relation_type in NEIGHBORHOOD_RELATIONS
            and (source in neighborhood_keys or target in neighborhood_keys)
        ]
    baseline_delta: BaselineDelta | None = None
    impacts: list[dict] = []
    validations: list[dict] = []

    if prompt_mode == MODE_DELTA:
        if baseline.parent_baseline_id is None:
            raise ValueError("DELTA_UPDATE requires a parent baseline")
        parent = baseline_repo.get_baseline_by_id(session, baseline.parent_baseline_id)
        if parent is None:
            raise ValueError("Parent baseline not found")
        full_delta = diff_baselines(session, parent, baseline)
        if neighborhood_keys is None:
            baseline_delta = full_delta
        else:
            baseline_delta = _filter_delta_strict(full_delta, neighborhood_keys)

        proposal = _proposal_for_baseline(session, baseline)
        if proposal is not None:
            for impact in proposal.impacts:
                if neighborhood_keys is None or (
                    impact.affected_entity_key in neighborhood_keys
                    or impact.source_entity_key in neighborhood_keys
                ):
                    impacts.append(
                        {
                            "source_entity_key": impact.source_entity_key,
                            "affected_entity_key": impact.affected_entity_key,
                            "impact_type": impact.impact_type,
                            "explanation": impact.explanation,
                            "reasoning_path": list(impact.reasoning_path or []),
                        }
                    )
            for validation in proposal.validations:
                validations.append(
                    {
                        "rule_id": validation.rule_id,
                        "code": validation.code,
                        "outcome": validation.outcome,
                        "severity": validation.severity,
                        "message": validation.message,
                        "affected_entity_keys": list(
                            validation.affected_entity_keys or []
                        ),
                    }
                )

    return PromptBuildContext(
        baseline=baseline,
        scope_type=scope_type,
        scope_entity_key=scope_entity_key,
        prompt_mode=prompt_mode,
        task_text=task_text,
        target_entity=target_entity,
        entities=selected_entities,
        relations=selected_relations,
        id_to_key=id_to_key,
        baseline_delta=baseline_delta,
        impacts=impacts,
        validations=validations,
    )
