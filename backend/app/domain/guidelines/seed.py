import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.domain.guidelines.schemas import GuidelineSourceCreate
from app.persistence.database import get_engine
from app.persistence.models.guideline import GuidelineSource

DEFAULT_MANIFEST_PATH = Path(__file__).resolve().parents[4] / "data" / "guidelines" / "manifest.json"


def seed_guideline_sources(
    session: Session,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
) -> int:
    """Idempotently upsert G01-G05 guideline_sources from the versioned manifest."""
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    count = 0
    for item in payload["sources"]:
        validated = GuidelineSourceCreate(**item)
        existing = session.get(GuidelineSource, validated.guideline_id.value)
        if existing is None:
            existing = GuidelineSource(guideline_id=validated.guideline_id.value)
            session.add(existing)

        existing.official_title = validated.official_title
        existing.issuing_body = validated.issuing_body
        existing.version_year = validated.version_year
        existing.publication_date = validated.publication_date
        existing.source_url = validated.source_url
        existing.retrieved_at = validated.retrieved_at
        existing.file_path = validated.file_path
        existing.sha256_checksum = validated.sha256_checksum
        existing.page_count = validated.page_count
        existing.archive_status = validated.archive_status.value
        existing.licensing_notes = validated.licensing_notes
        existing.permitted_use = validated.permitted_use
        existing.parallel_publications = validated.parallel_publications
        existing.correction_notices = validated.correction_notices
        existing.section_page_map = validated.section_page_map
        count += 1

    session.commit()
    return count


if __name__ == "__main__":
    with Session(get_engine()) as db:
        seeded = seed_guideline_sources(db)
        print(f"Seeded {seeded} guideline_sources records.")
