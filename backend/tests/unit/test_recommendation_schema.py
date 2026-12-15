from datetime import date

import pytest
from pydantic import ValidationError

from app.domain.guidelines.schemas import FrozenGuidelineId
from app.domain.recommendations.schemas import (
    RO_SCHEMA_VERSION,
    RecommendationObject,
    ReviewStatus,
    SourceSpan,
    verify_source_span_against_manifest,
)


def _valid_span() -> SourceSpan:
    return SourceSpan(
        section="Chapter 3: Delaying CKD progression",
        pdf_page=45,
        printed_page="S160",
        source_span_text="We recommend initiating an SGLT2i in patients with T2DM and CKD when eGFR >= 20 mL/min/1.73 m2.",
    )


def test_valid_ro_and_immutable_version_id() -> None:
    ro = RecommendationObject(
        ro_id="RO-G01-001",
        guideline_id=FrozenGuidelineId.G01,
        guideline_version_year=2024,
        publication_date=date(2024, 4, 1),
        source_span=_valid_span(),
        original_text="We recommend initiating an SGLT2i in patients with T2DM and CKD when eGFR >= 20.",
        normalized_statement="Initiate SGLT2i if T2DM, CKD, and eGFR >= 20 mL/min/1.73m2.",
        required_facts=["egfr"],
        predicate_logic={"all": [{"fact": "egfr", "op": ">=", "value": 20}]},
        units_thresholds={"egfr": {"value": 20, "unit": "mL/min/1.73m2"}},
        evidence_strength="1A",
        recommendation_strength="Strong",
    )
    assert ro.schema_version == RO_SCHEMA_VERSION
    assert ro.review_status == ReviewStatus.DRAFT
    assert ro.ro_version_id is not None
    assert ro.ro_version_id.startswith("RO-G01-001-v-")


def test_missing_or_blank_source_span_rejected() -> None:
    with pytest.raises(ValidationError):
        SourceSpan(
            section="   ",
            pdf_page=10,
            source_span_text="Valid text",
        )

    with pytest.raises(ValidationError):
        SourceSpan(
            section="Chapter 1",
            pdf_page=10,
            source_span_text="   ",
        )

    with pytest.raises(ValidationError):
        RecommendationObject(
            ro_id="RO-G01-002",
            guideline_id=FrozenGuidelineId.G01,
            guideline_version_year=2024,
            source_span=SourceSpan(section="Ch 1", pdf_page=0, source_span_text="Text"),
            original_text="Text",
            normalized_statement="Normalized",
        )


def test_ambiguous_ro_preserved_without_forcing_logic() -> None:
    ro = RecommendationObject(
        ro_id="RO-G01-003",
        guideline_id=FrozenGuidelineId.G01,
        guideline_version_year=2024,
        source_span=_valid_span(),
        original_text="Consider therapy in selected patients based on clinical judgment.",
        normalized_statement="Consider therapy based on clinical judgment.",
        predicate_logic=None,
        is_ambiguous=True,
        ambiguity_notes="Qualitative 'selected patients' threshold cannot be deterministically encoded.",
        review_status=ReviewStatus.AMBIGUOUS,
    )
    assert ro.is_ambiguous is True
    assert ro.predicate_logic is None
    assert ro.review_status == ReviewStatus.AMBIGUOUS


def test_ro_serialization_round_trip() -> None:
    ro = RecommendationObject(
        ro_id="RO-G04-001",
        guideline_id=FrozenGuidelineId.G04,
        guideline_version_year=2022,
        source_span=_valid_span(),
        original_text="Original recommendation text.",
        normalized_statement="Normalized recommendation statement.",
        required_facts=["egfr", "hba1c"],
    )
    json_str = ro.model_dump_json()
    restored = RecommendationObject.model_validate_json(json_str)
    assert restored == ro
    assert restored.ro_version_id == ro.ro_version_id


def test_ro_immutability_and_version_id_tampering_rejected() -> None:
    ro = RecommendationObject(
        ro_id="RO-G01-004",
        guideline_id=FrozenGuidelineId.G01,
        guideline_version_year=2024,
        source_span=_valid_span(),
        original_text="Original text.",
        normalized_statement="Normalized statement.",
    )
    with pytest.raises(ValidationError):
        ro.ro_id = "TAMPERED"  # type: ignore[misc]

    with pytest.raises(ValidationError):
        RecommendationObject(
            ro_id="RO-G01-004",
            ro_version_id="RO-G01-004-v-0000000000000000",
            guideline_id=FrozenGuidelineId.G01,
            guideline_version_year=2024,
            source_span=_valid_span(),
            original_text="Original text.",
            normalized_statement="Normalized statement.",
        )


def test_source_span_manifest_verification_without_processing_g02() -> None:
    manifest = {
        "G01": {"version_year": 2024, "page_count": 199, "permitted_use": "RESEARCH_NON_COMMERCIAL"},
        "G02": {"version_year": 2026, "page_count": 377, "permitted_use": "NOT_CLEARED_FOR_TEXT_MINING_ML"},
    }
    ro_g01 = RecommendationObject(
        ro_id="RO-G01-005",
        guideline_id=FrozenGuidelineId.G01,
        guideline_version_year=2024,
        source_span=_valid_span(),
        original_text="Text",
        normalized_statement="Normalized",
    )
    ro_g02 = RecommendationObject(
        ro_id="RO-G02-001",
        guideline_id=FrozenGuidelineId.G02,
        guideline_version_year=2026,
        source_span=SourceSpan(section="Section 10", pdf_page=100, source_span_text="Placeholder span"),
        original_text="Text",
        normalized_statement="Normalized",
    )
    ro_bad_page = RecommendationObject(
        ro_id="RO-G01-006",
        guideline_id=FrozenGuidelineId.G01,
        guideline_version_year=2024,
        source_span=SourceSpan(section="Ch 1", pdf_page=999, source_span_text="Out of bounds"),
        original_text="Text",
        normalized_statement="Normalized",
    )
    assert verify_source_span_against_manifest(ro_g01, manifest) is True
    assert verify_source_span_against_manifest(ro_g02, manifest) is True
    assert verify_source_span_against_manifest(ro_bad_page, manifest) is False


def test_ro_nested_immutability_and_hash_sensitivity() -> None:
    ro1 = RecommendationObject(
        ro_id="RO-G01-007",
        guideline_id=FrozenGuidelineId.G01,
        guideline_version_year=2024,
        source_span=_valid_span(),
        original_text="Original text.",
        normalized_statement="Normalized statement.",
        condition_scope=["T2DM", "CKD"],
        required_facts=["egfr"],
        predicate_logic={"all": [{"fact": "egfr", "op": ">=", "value": 20}]},
        reviewer_provenance={"role": "clinician", "org": "research_team"},
    )
    ro2 = RecommendationObject(
        ro_id="RO-G01-007",
        guideline_id=FrozenGuidelineId.G01,
        guideline_version_year=2024,
        source_span=_valid_span(),
        original_text="Original text.",
        normalized_statement="Normalized statement.",
        condition_scope=["T2DM", "CKD", "HTN"],
        required_facts=["egfr"],
        predicate_logic={"all": [{"fact": "egfr", "op": ">=", "value": 20}]},
        reviewer_provenance={"role": "clinician", "org": "research_team"},
    )
    assert ro1.ro_version_id != ro2.ro_version_id

    with pytest.raises(AttributeError):
        ro1.required_facts.append("hba1c")  # type: ignore[attr-defined]

    with pytest.raises(TypeError):
        ro1.predicate_logic["new_key"] = "mutated"  # type: ignore[index]

    with pytest.raises(TypeError):
        ro1.reviewer_provenance["role"] = "tampered"  # type: ignore[index]


def test_missing_data_policy_validation_round_trip_and_hash() -> None:
    ro = RecommendationObject(
        ro_id="RO-G01-008",
        guideline_id=FrozenGuidelineId.G01,
        guideline_version_year=2024,
        source_span=_valid_span(),
        original_text="Original text.",
        normalized_statement="Normalized statement.",
        required_facts=["egfr"],
        missing_data_policy={"egfr": "INSUFFICIENT_CONTEXT"},
    )
    restored = RecommendationObject.model_validate_json(ro.model_dump_json())
    assert restored == ro
    assert restored.ro_version_id == ro.ro_version_id

    with pytest.raises(ValidationError):
        RecommendationObject(
            ro_id="RO-G01-008",
            guideline_id=FrozenGuidelineId.G01,
            guideline_version_year=2024,
            source_span=_valid_span(),
            original_text="Original text.",
            normalized_statement="Normalized statement.",
            required_facts=["egfr"],
            missing_data_policy={"egfr": "INVALID_REASON"},
        )

    with pytest.raises(ValidationError):
        RecommendationObject(
            ro_id="RO-G01-008",
            guideline_id=FrozenGuidelineId.G01,
            guideline_version_year=2024,
            source_span=_valid_span(),
            original_text="Original text.",
            normalized_statement="Normalized statement.",
            required_facts=["egfr"],
            missing_data_policy={"hba1c": "MISSING_VALUE"},
        )
