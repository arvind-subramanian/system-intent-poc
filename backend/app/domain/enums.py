from enum import StrEnum


class EntityType(StrEnum):
    GOAL = "Goal"
    REQUIREMENT = "Requirement"
    CONSTRAINT = "Constraint"
    ASSUMPTION = "Assumption"
    DESIGN_DECISION = "DesignDecision"
    SYSTEM_ELEMENT = "SystemElement"
    VERIFICATION = "Verification"
    EVIDENCE = "Evidence"


class RelationType(StrEnum):
    REFINES = "refines"
    DEPENDS_ON = "depends_on"
    CONSTRAINS = "constrains"
    ALLOCATED_TO = "allocated_to"
    IMPLEMENTED_BY = "implemented_by"
    PART_OF = "part_of"
    SUPPORTED_BY = "supported_by"
    VERIFIED_BY = "verified_by"
    VALID_UNDER = "valid_under"
    JUSTIFIED_BY = "justified_by"
    CHALLENGES = "challenges"
    SUPERSEDES = "supersedes"


class BaselineStatus(StrEnum):
    CURRENT = "CURRENT"
    HISTORICAL = "HISTORICAL"


class EntityStatus(StrEnum):
    ACTIVE = "active"
    STALE = "stale"


class ImpactType(StrEnum):
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    EVIDENCE_STALE = "EVIDENCE_STALE"
    DESIGN_REVIEW_REQUIRED = "DESIGN_REVIEW_REQUIRED"
    REVERIFICATION_REQUIRED = "REVERIFICATION_REQUIRED"
    REQUIREMENT_AT_RISK = "REQUIREMENT_AT_RISK"


class Modality(StrEnum):
    TEXT = "TEXT"
    IMAGE = "IMAGE"
    AUDIO = "AUDIO"
    VIDEO = "VIDEO"


class ObservationType(StrEnum):
    STATEMENT = "STATEMENT"
    DESIGN_OBSERVATION = "DESIGN_OBSERVATION"
    MEASUREMENT = "MEASUREMENT"


class ProposalStatus(StrEnum):
    DRAFT = "DRAFT"
    ANALYZED = "ANALYZED"
    AWAITING_REVIEW = "AWAITING_REVIEW"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"


class OperationType(StrEnum):
    CREATE_ENTITY = "CREATE_ENTITY"
    UPDATE_ENTITY = "UPDATE_ENTITY"
    CREATE_RELATION = "CREATE_RELATION"
    REMOVE_RELATION = "REMOVE_RELATION"
    SUPERSEDE_ENTITY = "SUPERSEDE_ENTITY"
    MARK_EVIDENCE_STALE = "MARK_EVIDENCE_STALE"
    CREATE_VERIFICATION_OBLIGATION = "CREATE_VERIFICATION_OBLIGATION"


class OperationOrigin(StrEnum):
    AGENT_INTERPRETATION = "AGENT_INTERPRETATION"
    DETERMINISTIC_RULE = "DETERMINISTIC_RULE"
    HUMAN = "HUMAN"


class DecisionType(StrEnum):
    ACCEPT = "ACCEPT"
    REJECT = "REJECT"


class ValidationOutcome(StrEnum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


class ValidationSeverity(StrEnum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
