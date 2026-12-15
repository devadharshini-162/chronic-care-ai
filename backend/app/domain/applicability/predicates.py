from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from app.domain.facts.snapshot import FactStatus, PatientSnapshot

PREDICATE_INTERPRETER_VERSION = "1.0.0"


class PredicateOutcome(str, Enum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    UNKNOWN = "UNKNOWN"


class PredicateOp(str, Enum):
    EQ = "=="
    NE = "!="
    LT = "<"
    LE = "<="
    GT = ">"
    GE = ">="
    IN = "in"
    NOT_IN = "not_in"
    EXISTS = "exists"
    AGE_DAYS_LE = "age_days_le"
    AGE_DAYS_GE = "age_days_ge"


_NUMERIC_OPS = {
    PredicateOp.LT,
    PredicateOp.LE,
    PredicateOp.GT,
    PredicateOp.GE,
    PredicateOp.AGE_DAYS_LE,
    PredicateOp.AGE_DAYS_GE,
}
_TEMPORAL_OPS = {PredicateOp.AGE_DAYS_LE, PredicateOp.AGE_DAYS_GE}
_COLLECTION_OPS = {PredicateOp.IN, PredicateOp.NOT_IN}
_ALLOWED_LEAF_KEYS = {"fact", "op", "value", "unit"}


class PredicateEvalResult(BaseModel):
    outcome: PredicateOutcome
    interpreter_version: str = PREDICATE_INTERPRETER_VERSION
    missing_facts: list[str] = Field(default_factory=list)
    unknown_reasons: dict[str, str] = Field(default_factory=dict)
    facts_used: list[str] = Field(default_factory=list)


def extract_referenced_facts(node: dict[str, Any]) -> set[str]:
    """Return all normalized fact codes referenced by a predicate tree."""
    if "all" in node:
        facts: set[str] = set()
        for child in node["all"]:
            facts |= extract_referenced_facts(child)
        return facts
    if "any" in node:
        facts = set()
        for child in node["any"]:
            facts |= extract_referenced_facts(child)
        return facts
    if "not" in node:
        return extract_referenced_facts(node["not"])
    return {node["fact"].strip().lower()}


def validate_predicate(
    node: Any,
    required_facts: set[str] | list[str] | tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Validate a predicate dictionary against the frozen predicate language."""
    if not isinstance(node, dict) or not node:
        raise ValueError("Predicate node must be a non-empty dictionary.")

    combinators = [k for k in ("all", "any", "not") if k in node]
    if len(combinators) > 1:
        raise ValueError(f"Conflicting combinator keys in predicate node: {combinators}")

    if combinators:
        comb = combinators[0]
        if set(node.keys()) != {comb}:
            raise ValueError(f"Combinator node '{comb}' must not contain extra keys.")
        if comb in ("all", "any"):
            children = node[comb]
            if not isinstance(children, list) or not children:
                raise ValueError(f"'{comb}' combinator must be a non-empty list.")
            for child in children:
                validate_predicate(child, required_facts=None)
        else:
            validate_predicate(node["not"], required_facts=None)
    else:
        extra_keys = set(node.keys()) - _ALLOWED_LEAF_KEYS
        if extra_keys:
            raise ValueError(f"Unexpected keys in leaf predicate: {sorted(extra_keys)}")

        fact = node.get("fact")
        op_raw = node.get("op")
        if not isinstance(fact, str) or not fact.strip():
            raise ValueError("Leaf predicate must include a non-blank 'fact' string.")
        try:
            op = PredicateOp(op_raw)
        except ValueError as exc:
            raise ValueError(f"Unsupported predicate operator: {op_raw!r}") from exc

        if op != PredicateOp.EXISTS and "value" not in node:
            raise ValueError(f"Operator '{op.value}' requires a 'value' field.")

        val = node.get("value")
        if op in _NUMERIC_OPS and (isinstance(val, bool) or not isinstance(val, (int, float))):
            raise ValueError(f"Operator '{op.value}' requires a numeric 'value'.")
        if op in _TEMPORAL_OPS and val < 0:
            raise ValueError(f"Temporal operator '{op.value}' requires a non-negative 'value'.")
        if op in _COLLECTION_OPS and not isinstance(val, (list, tuple, set)):
            raise ValueError(f"Operator '{op.value}' requires a list/collection 'value'.")

    if required_facts is not None:
        declared = {f.strip().lower() for f in required_facts}
        referenced = extract_referenced_facts(node)
        undeclared = sorted(referenced - declared)
        if undeclared:
            raise ValueError(
                f"Predicate references facts not declared in required_facts: {undeclared}"
            )

    return node


def _eval_leaf(
    node: dict[str, Any],
    snapshot: PatientSnapshot,
    missing_facts: list[str],
    unknown_reasons: dict[str, str],
    facts_used: list[str],
    missing_data_policy: dict[str, str] | None = None,
) -> PredicateOutcome:
    fact_code = node["fact"].strip().lower()
    op = PredicateOp(node["op"])
    fact = snapshot.facts.get(fact_code)

    if fact is None:
        if fact_code not in missing_facts:
            missing_facts.append(fact_code)
        reason = (missing_data_policy or {}).get(fact_code, FactStatus.MISSING_VALUE.value)
        unknown_reasons[fact_code] = reason
        return PredicateOutcome.UNKNOWN

    if fact.status != FactStatus.VALID or fact.canonical_value is None:
        unknown_reasons[fact_code] = fact.status.value
        return PredicateOutcome.UNKNOWN

    if (fact.valid_from is not None and snapshot.assessed_as_of < fact.valid_from) or (
        fact.valid_to is not None and snapshot.assessed_as_of > fact.valid_to
    ):
        unknown_reasons[fact_code] = "OUTSIDE_VALIDITY_WINDOW"
        return PredicateOutcome.UNKNOWN

    if fact_code not in facts_used:
        facts_used.append(fact_code)

    if op == PredicateOp.EXISTS:
        return PredicateOutcome.TRUE

    if op in _TEMPORAL_OPS:
        if fact.observed_at is None:
            unknown_reasons[fact_code] = "MISSING_OBSERVED_AT"
            return PredicateOutcome.UNKNOWN
        age_days = (snapshot.assessed_as_of - fact.observed_at).total_seconds() / 86400.0
        expected_days = float(node["value"])
        if op == PredicateOp.AGE_DAYS_LE:
            return PredicateOutcome.TRUE if age_days <= expected_days else PredicateOutcome.FALSE
        return PredicateOutcome.TRUE if age_days >= expected_days else PredicateOutcome.FALSE

    actual = fact.canonical_value
    expected = node["value"]

    if op == PredicateOp.EQ:
        return PredicateOutcome.TRUE if actual == expected else PredicateOutcome.FALSE
    if op == PredicateOp.NE:
        return PredicateOutcome.TRUE if actual != expected else PredicateOutcome.FALSE
    if op == PredicateOp.LT:
        return PredicateOutcome.TRUE if actual < expected else PredicateOutcome.FALSE
    if op == PredicateOp.LE:
        return PredicateOutcome.TRUE if actual <= expected else PredicateOutcome.FALSE
    if op == PredicateOp.GT:
        return PredicateOutcome.TRUE if actual > expected else PredicateOutcome.FALSE
    if op == PredicateOp.GE:
        return PredicateOutcome.TRUE if actual >= expected else PredicateOutcome.FALSE
    if op == PredicateOp.IN:
        return PredicateOutcome.TRUE if actual in expected else PredicateOutcome.FALSE
    if op == PredicateOp.NOT_IN:
        return PredicateOutcome.TRUE if actual not in expected else PredicateOutcome.FALSE

    raise ValueError(f"Unhandled operator: {op}")


def _eval_node(
    node: dict[str, Any],
    snapshot: PatientSnapshot,
    missing_facts: list[str],
    unknown_reasons: dict[str, str],
    facts_used: list[str],
    missing_data_policy: dict[str, str] | None = None,
) -> PredicateOutcome:
    if "all" in node:
        outcomes = [
            _eval_node(c, snapshot, missing_facts, unknown_reasons, facts_used, missing_data_policy)
            for c in node["all"]
        ]
        if PredicateOutcome.FALSE in outcomes:
            return PredicateOutcome.FALSE
        if PredicateOutcome.UNKNOWN in outcomes:
            return PredicateOutcome.UNKNOWN
        return PredicateOutcome.TRUE

    if "any" in node:
        outcomes = [
            _eval_node(c, snapshot, missing_facts, unknown_reasons, facts_used, missing_data_policy)
            for c in node["any"]
        ]
        if PredicateOutcome.TRUE in outcomes:
            return PredicateOutcome.TRUE
        if PredicateOutcome.UNKNOWN in outcomes:
            return PredicateOutcome.UNKNOWN
        return PredicateOutcome.FALSE

    if "not" in node:
        inner = _eval_node(node["not"], snapshot, missing_facts, unknown_reasons, facts_used, missing_data_policy)
        if inner == PredicateOutcome.TRUE:
            return PredicateOutcome.FALSE
        if inner == PredicateOutcome.FALSE:
            return PredicateOutcome.TRUE
        return PredicateOutcome.UNKNOWN

    return _eval_leaf(node, snapshot, missing_facts, unknown_reasons, facts_used, missing_data_policy)


def evaluate_predicate(
    predicate: dict[str, Any],
    snapshot: PatientSnapshot,
    required_facts: set[str] | list[str] | tuple[str, ...] | None = None,
    missing_data_policy: dict[str, str] | None = None,
) -> PredicateEvalResult:
    """Safely and deterministically evaluate a validated predicate against a PatientSnapshot."""
    validate_predicate(predicate, required_facts=required_facts)
    missing_facts: list[str] = []
    unknown_reasons: dict[str, str] = {}
    facts_used: list[str] = []

    outcome = _eval_node(predicate, snapshot, missing_facts, unknown_reasons, facts_used, missing_data_policy)
    return PredicateEvalResult(
        outcome=outcome,
        interpreter_version=PREDICATE_INTERPRETER_VERSION,
        missing_facts=missing_facts,
        unknown_reasons=unknown_reasons,
        facts_used=facts_used,
    )
