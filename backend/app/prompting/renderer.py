"""Deterministic Markdown prompt renderer."""

from __future__ import annotations

import json

from app.domain.enums import EntityType
from app.domain.models import IntentEntity
from app.prompting.context_builder import (
    MODE_DELTA,
    SCOPE_SYSTEM,
    PromptBuildContext,
)
from app.prompting.fingerprints import sha256_hex

BUILDER_VERSION = "prompt-builder-v1"
TEMPLATE_VERSION = "v1"

OPERATING_INSTRUCTIONS = """## Operating Instructions

You are working against accepted System Intent.

Treat:
- Requirements and Constraints as normative.
- Assumptions as contextual beliefs, not requirements.
- Design Decisions as accepted engineering commitments.
- Evidence as valid only under its stated context.

Do not silently reinterpret or modify accepted intent.

If a requested task conflicts with accepted intent, identify the conflict rather than changing the intent.

When proposing engineering changes, refer to System Intent entity IDs where possible.
"""


def _entity_block(entity: IntentEntity) -> str:
    attrs = json.dumps(entity.attributes or {}, sort_keys=True, indent=2)
    return (
        f"### {entity.entity_key}\n"
        f"**{entity.title}** ({entity.entity_type}, status={entity.status})\n\n"
        f"{entity.canonical_text}\n\n"
        f"```json\n{attrs}\n```\n"
    )


def _section(title: str, entities: list[IntentEntity]) -> str:
    if not entities:
        return f"## {title}\n\n_None in scope._\n"
    parts = [f"## {title}\n"]
    for entity in entities:
        parts.append(_entity_block(entity))
    return "\n".join(parts)


def _delta_section(ctx: PromptBuildContext) -> str:
    delta = ctx.baseline_delta
    if delta is None:
        return "## Baseline Delta\n\n_No delta available._\n"
    lines = [
        "## Baseline Delta",
        "",
        f"From baseline `{delta.from_version}` → `{delta.to_version}`.",
        "",
        "### Entity changes",
        "",
    ]
    if not delta.entity_changes:
        lines.append("_No entity changes in scope._")
    else:
        for change in delta.entity_changes:
            lines.append(f"- **{change.change}** `{change.entity_key}`")
            if change.change == "MODIFIED" and change.before and change.after:
                before_attrs = change.before.get("attributes") or {}
                after_attrs = change.after.get("attributes") or {}
                for key in sorted(set(before_attrs) | set(after_attrs)):
                    if before_attrs.get(key) != after_attrs.get(key):
                        lines.append(
                            f"  - `{key}`: {before_attrs.get(key)!r} → {after_attrs.get(key)!r}"
                        )
                if change.before.get("status") != change.after.get("status"):
                    lines.append(
                        f"  - status: {change.before.get('status')!r} → {change.after.get('status')!r}"
                    )
            elif change.after:
                lines.append(f"  - {change.after.get('title')}")
    lines.extend(["", "### Relation changes", ""])
    if not delta.relation_changes:
        lines.append("_No relation changes in scope._")
    else:
        for change in delta.relation_changes:
            lines.append(f"- **{change.change}** `{change.relation_key}`")
    lines.append("")
    return "\n".join(lines)


def _impacts_section(ctx: PromptBuildContext) -> str:
    lines = ["## Deterministic Impacts (from accepted proposal)", ""]
    if not ctx.impacts:
        lines.append("_No recorded impacts._")
    else:
        for impact in ctx.impacts:
            lines.append(
                f"- **{impact['impact_type']}** "
                f"`{impact['source_entity_key']}` → `{impact['affected_entity_key']}`: "
                f"{impact['explanation']}"
            )
    lines.extend(["", "## Validations", ""])
    if not ctx.validations:
        lines.append("_No recorded validations._")
    else:
        for item in ctx.validations:
            lines.append(
                f"- `{item['rule_id']}` / `{item['code']}`: "
                f"{item['outcome']} ({item['severity']}) — {item['message']}"
            )
    lines.append("")
    return "\n".join(lines)


def _task_section(task_text: str | None) -> str:
    if task_text and task_text.strip():
        return f"## Task\n\n{task_text.strip()}\n"
    return (
        "## Task\n\n"
        "No explicit task was supplied. Use the above System Intent as authoritative "
        "context for subsequent engineering work.\n"
    )


def _relations_section(ctx: PromptBuildContext) -> str:
    lines = ["## Relevant Relations", ""]
    if not ctx.relations:
        lines.append("_None in scope._")
    else:
        for rel in ctx.relations:
            source = ctx.id_to_key.get(rel.source_entity_id, "?")
            target = ctx.id_to_key.get(rel.target_entity_id, "?")
            lines.append(f"- `{source}` **{rel.relation_type}** `{target}`")
    lines.append("")
    return "\n".join(lines)


def render_markdown(ctx: PromptBuildContext) -> str:
    goals = ctx.entities_by_type(EntityType.GOAL.value)
    requirements = ctx.entities_by_type(EntityType.REQUIREMENT.value)
    constraints = ctx.entities_by_type(EntityType.CONSTRAINT.value)
    assumptions = ctx.entities_by_type(EntityType.ASSUMPTION.value)
    decisions = ctx.entities_by_type(EntityType.DESIGN_DECISION.value)
    elements = ctx.entities_by_type(EntityType.SYSTEM_ELEMENT.value)
    evidence = ctx.entities_by_type(EntityType.EVIDENCE.value) + ctx.entities_by_type(
        EntityType.VERIFICATION.value
    )

    if ctx.scope_type == SCOPE_SYSTEM:
        header = (
            f"# System Engineering Context\n\n"
            f"Baseline: `{ctx.baseline.version}`\n"
            f"Status: `{ctx.baseline.status}`\n"
            f"Scope: Complete System\n"
            f"Mode: `{ctx.prompt_mode}`\n"
        )
        body_core = "\n".join(
            [
                OPERATING_INSTRUCTIONS,
                _section("Goals", goals),
                _section("Requirements", requirements),
                _section("Constraints", constraints),
                _section("Assumptions", assumptions),
                _section("Design Decisions", decisions),
                _section("System Elements", elements),
                _section("Evidence and Verification", evidence),
                _relations_section(ctx),
            ]
        )
    else:
        target = ctx.target_entity
        assert target is not None
        header = (
            f"# System Element Engineering Context\n\n"
            f"Baseline: `{ctx.baseline.version}`\n"
            f"Status: `{ctx.baseline.status}`\n"
            f"Scope: `{target.entity_key}` — {target.title}\n"
            f"Mode: `{ctx.prompt_mode}`\n"
        )
        body_core = "\n".join(
            [
                OPERATING_INSTRUCTIONS,
                "## Element\n",
                _entity_block(target),
                _section("Requirements Allocated to this Element", requirements),
                _section("Constraints", constraints),
                _section("Assumptions", assumptions),
                _section("Design Decisions", decisions),
                _section("Related System Elements", [
                    e for e in elements if e.entity_key != target.entity_key
                ]),
                _section("Evidence and Verification", evidence),
                _relations_section(ctx),
            ]
        )

    parts = [header, body_core]
    if ctx.prompt_mode == MODE_DELTA:
        parts.append(_delta_section(ctx))
        parts.append(_impacts_section(ctx))
    parts.append(_task_section(ctx.task_text))
    return "\n".join(parts).strip() + "\n"


def content_hash(content: str) -> str:
    return sha256_hex(content)
