import hashlib
import json
from datetime import date, datetime
from enum import Enum
from types import MappingProxyType
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_serializer, model_validator

from app.domain.guidelines.schemas import FrozenGuidelineId

RO_SCHEMA_VERSION = "1.0.0"


class ReviewStatus(str, Enum):
    DRAFT = "DRAFT"
    REVIEWED = "REVIEWED"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
    APPROVED = "APPROVED"
    AMBIGUOUS = "AMBIGUOUS"
    REJECTED = "REJECTED"


def _freeze_value(value: Any) -> Any:
    """Recursively freeze dicts into MappingProxyType and lists into tuples."""
    if isinstance(value, dict):
        return MappingProxyType({k: _freeze_value(v) for k, v in value.items()})
    if isinstance(value, MappingProxyType):
        return MappingProxyType({k: _freeze_value(v) for k, v in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_value(v) for v in value)
    return value


def _to_jsonable(value: Any) -> Any:
    """Convert MappingProxyType and tuples back to standard JSON-serializable types."""
    if isinstance(value, MappingProxyType):
        return {k: _to_jsonable(v) for k, v in value.items()}
    if isinstance(value, dict):
        return {k: _to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_jsonable(v) for v in value]
    return value


class SourceSpan(BaseModel):
    """Exact traceable location and verbatim excerpt in a frozen guideline."""

    model_config = ConfigDict(frozen=True)

    section: str = Field(..., min_length=1, max_length=256)
    pdf_page: int = Field(..., ge=1)
    printed_page: str | None = Field(default=None, max_length=64)
    source_span_text: str = Field(..., min_length=1)

    @model_validator(mode="after")
    def validate_non_blank_fields(self) -> "SourceSpan":
        if not self.section.strip():
            raise ValueError("SourceSpan.section must not be blank.")
        if not self.source_span_text.strip():
            raise ValueError("SourceSpan.source_span_text must not be blank.")
        return self


class RecommendationObject(BaseModel):
    """Frozen Recommendation Object (RO) schema."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    ro_id: str = Field(..., min_length=1, max_length=64)
    schema_version: str = Field(default=RO_SCHEMA_VERSION)
    ro_version_id: str | None = Field(default=None, max_length=64)

    guideline_id: FrozenGuidelineId
    guideline_version_year: int = Field(..., ge=2000, le=2100)
    publication_date: date | None = None

    source_span: SourceSpan
    original_text: str = Field(..., min_length=1)
    normalized_statement: str = Field(..., min_length=1)

    condition_scope: tuple[str, ...] = Field(default_factory=tuple)
    population_criteria: tuple[str, ...] = Field(default_factory=tuple)
    inclusion_criteria: tuple[str, ...] = Field(default_factory=tuple)
    exclusion_criteria: tuple[str, ...] = Field(default_factory=tuple)
    required_facts: tuple[str, ...] = Field(default_factory=tuple)

    predicate_logic: MappingProxyType[str, Any] | dict[str, Any] | None = None
    units_thresholds: MappingProxyType[str, Any] | dict[str, dict[str, Any]] = Field(
        default_factory=dict
    )
    temporal_constraints: MappingProxyType[str, Any] | dict[str, Any] = Field(
        default_factory=dict
    )
    missing_data_policy: MappingProxyType[str, str] | dict[str, str] = Field(
        default_factory=dict
    )
    exceptions: tuple[str, ...] = Field(default_factory=tuple)

    evidence_strength: str | None = Field(default=None, max_length=64)
    recommendation_strength: str | None = Field(default=None, max_length=64)

    is_ambiguous: bool = False
    ambiguity_notes: str | None = None

    review_status: ReviewStatus = ReviewStatus.DRAFT
    extraction_source: str = Field(default="human_or_draft", max_length=128)
    reviewer_id: str | None = Field(default=None, max_length=128)
    reviewed_at: datetime | None = None
    reviewer_provenance: MappingProxyType[str, Any] | dict[str, Any] = Field(
        default_factory=dict
    )

    @field_serializer(
        "predicate_logic",
        "units_thresholds",
        "temporal_constraints",
        "missing_data_policy",
        "reviewer_provenance",
    )
    def _serialize_frozen_mappings(self, value: Any) -> Any:
        return _to_jsonable(value)

    @model_validator(mode="after")
    def validate_ro_invariants(self) -> "RecommendationObject":
        if not self.ro_id.strip():
            raise ValueError("ro_id must not be blank.")
        if not self.original_text.strip() or not self.normalized_statement.strip():
            raise ValueError("original_text and normalized_statement must not be blank.")
        if self.is_ambiguous and not (self.ambiguity_notes and self.ambiguity_notes.strip()):
            raise ValueError("Ambiguous ROs must include ambiguity_notes.")

        allowed_missing_reasons = {
            "MISSING_VALUE",
            "INSUFFICIENT_CONTEXT",
            "STALE_VALUE",
            "CONFLICTING_VALUES",
            "AMBIGUOUS_UNIT",
        }
        declared_facts = {f.strip().lower() for f in self.required_facts}
        for fact_key, reason in self.missing_data_policy.items():
            if declared_facts and fact_key.strip().lower() not in declared_facts:
                raise ValueError(
                    f"missing_data_policy key '{fact_key}' is not declared in required_facts."
                )
            if reason not in allowed_missing_reasons:
                raise ValueError(
                    f"Invalid missing_data_policy reason '{reason}'; expected one of {sorted(allowed_missing_reasons)}."
                )

        # Deep-freeze nested dicts/lists so instances are truly immutable
        for field_name in (
            "predicate_logic",
            "units_thresholds",
            "temporal_constraints",
            "missing_data_policy",
            "reviewer_provenance",
        ):
            val = getattr(self, field_name)
            if val is not None:
                object.__setattr__(self, field_name, _freeze_value(val))

        expected_version_id = compute_ro_version_id(self)
        if self.ro_version_id is None:
            object.__setattr__(self, "ro_version_id", expected_version_id)
        elif self.ro_version_id != expected_version_id:
            raise ValueError(
                f"ro_version_id '{self.ro_version_id}' does not match deterministic hash '{expected_version_id}'."
            )
        return self


def compute_ro_version_id(ro: RecommendationObject) -> str:
    """Compute a deterministic, immutable version identifier across all version-defining RO fields."""
    canonical_payload = {
        "ro_id": ro.ro_id,
        "schema_version": ro.schema_version,
        "guideline_id": ro.guideline_id.value,
        "guideline_version_year": ro.guideline_version_year,
        "publication_date": ro.publication_date.isoformat() if ro.publication_date else None,
        "source_span": ro.source_span.model_dump(mode="json"),
        "original_text": ro.original_text,
        "normalized_statement": ro.normalized_statement,
        "condition_scope": list(ro.condition_scope),
        "population_criteria": list(ro.population_criteria),
        "inclusion_criteria": list(ro.inclusion_criteria),
        "exclusion_criteria": list(ro.exclusion_criteria),
        "required_facts": list(ro.required_facts),
        "predicate_logic": _to_jsonable(ro.predicate_logic),
        "units_thresholds": _to_jsonable(ro.units_thresholds),
        "temporal_constraints": _to_jsonable(ro.temporal_constraints),
        "missing_data_policy": _to_jsonable(ro.missing_data_policy),
        "exceptions": list(ro.exceptions),
        "evidence_strength": ro.evidence_strength,
        "recommendation_strength": ro.recommendation_strength,
        "is_ambiguous": ro.is_ambiguous,
        "ambiguity_notes": ro.ambiguity_notes,
    }
    encoded = json.dumps(canonical_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(encoded).hexdigest()[:16]
    return f"{ro.ro_id}-v-{digest}"


def verify_source_span_against_manifest(
    ro: RecommendationObject,
    manifest_sources: dict[str, dict[str, Any]],
) -> bool:
    """Manifest-level check (guideline ID, version year, PDF page bounds) without processing G02 text.

    Note: This is a manifest-level check, not verbatim passage verification against PDF text.
    """
    gid = ro.guideline_id.value
    if gid not in manifest_sources:
        return False
    entry = manifest_sources[gid]
    if entry.get("version_year") != ro.guideline_version_year:
        return False
    page_count = entry.get("page_count")
    if page_count is not None and ro.source_span.pdf_page > int(page_count):
        return False
    # Never extract or process text for G02 (NOT_CLEARED_FOR_TEXT_MINING_ML)
    return True
