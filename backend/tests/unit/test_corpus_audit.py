from app.domain.recommendations.audit import (
    MINIMUM_RO_COUNT,
    compute_corpus_coverage_audit,
)


def test_empty_corpus_audit_reports_blocked_gates() -> None:
    audit = compute_corpus_coverage_audit([])
    assert audit.total_records == 0
    assert audit.active_ro_count == 0
    assert audit.reviewed_count == 0
    assert audit.approved_executable_count == 0
    assert audit.meets_minimum_120 is False
    assert audit.meets_target_200 is False
    assert len(audit.blocked_gates) == 3
    assert any("G02_LICENSING" in g for g in audit.blocked_gates)
    assert any("CLINICAL_REVIEWER_AVAILABILITY" in g for g in audit.blocked_gates)
    assert any("RO_CORPUS_THRESHOLD" in g for g in audit.blocked_gates)


def test_audit_deduplicates_historical_versions_and_separates_reviewed_from_executable() -> None:
    records = [
        # Superseded v1 (should be excluded from active counts)
        {
            "ro_id": "RO-G01-001",
            "ro_version_id": "RO-G01-001-v-1111",
            "previous_version_id": None,
            "guideline_id": "G01",
            "review_status": "APPROVED",
            "is_executable": True,
            "is_ambiguous": False,
        },
        # Active v2 (REVIEWED, not yet APPROVED/executable)
        {
            "ro_id": "RO-G01-001",
            "ro_version_id": "RO-G01-001-v-2222",
            "previous_version_id": "RO-G01-001-v-1111",
            "guideline_id": "G01",
            "review_status": "REVIEWED",
            "is_executable": False,
            "is_ambiguous": False,
        },
    ] + [
        {
            "ro_id": f"RO-G01-{i:03d}",
            "ro_version_id": f"RO-G01-{i:03d}-v-1",
            "guideline_id": "G01",
            "review_status": "REVIEWED",
            "is_executable": False,
            "is_ambiguous": False,
        }
        for i in range(2, MINIMUM_RO_COUNT + 1)
    ] + [
        {
            "ro_id": "RO-G03-001",
            "ro_version_id": "RO-G03-001-v-1",
            "guideline_id": "G03",
            "review_status": "AMBIGUOUS",
            "is_executable": False,
            "is_ambiguous": True,
        }
    ]

    audit = compute_corpus_coverage_audit(
        records,
        clinical_reviewer_confirmed=True,
        g02_cleared_for_mining=True,
    )
    assert audit.total_records == MINIMUM_RO_COUNT + 2
    assert audit.active_ro_count == MINIMUM_RO_COUNT + 1
    assert audit.reviewed_count == MINIMUM_RO_COUNT
    assert audit.approved_executable_count == 0
    assert audit.ambiguous_count == 1
    assert audit.meets_minimum_120 is True
    assert audit.meets_target_200 is False
    assert audit.blocked_gates == []
