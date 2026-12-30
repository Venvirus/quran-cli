import pytest

from quran_cli.database import DatabaseError, connect, initialize_database
from quran_cli.import_arabic import (
    EXPECTED_AYAH_COUNTS,
    EXPECTED_TOTAL_AYAHS,
    import_arabic_dataset,
    load_arabic_file,
    validate_arabic_dataset,
)
from quran_cli.database import ValidationError


def full_payload():
    verses = []
    for surah, count in enumerate(EXPECTED_AYAH_COUNTS, start=1):
        for ayah in range(1, count + 1):
            verses.append({
                "surah_number": surah,
                "ayah_number": ayah,
                "arabic_text": f"آية {ayah} من السورة {surah}",
            })
    return {
        "format": "quran-cli.arabic",
        "format_version": 1,
        "metadata": {
            "dataset_key": "test-edition-uthmani-v1",
            "edition": "Test edition (synthetic fixtures only)",
            "source_name": "Unit test fixture",
            "source_url": "https://example.invalid/quran-data",
            "license": "Test-only; not for distribution",
            "attribution": "Synthetic test fixture, not Quran text",
            "text_type": "uthmani",
        },
        "verses": verses,
    }


def test_reference_counts_sum_to_expected_total():
    assert len(EXPECTED_AYAH_COUNTS) == 114
    assert EXPECTED_TOTAL_AYAHS == 6236
    assert sum(EXPECTED_AYAH_COUNTS) == 6236


def test_valid_complete_dataset_passes_validation():
    payload = full_payload()
    verses = validate_arabic_dataset(payload)
    assert len(verses) == 6236
    assert verses[0]["surah_number"] == 1
    assert verses[-1]["surah_number"] == 114
    assert verses[-1]["ayah_number"] == 6


def test_incomplete_dataset_is_rejected():
    payload = full_payload()
    payload["verses"].pop()
    with pytest.raises(ValidationError, match="incomplete or inconsistent"):
        validate_arabic_dataset(payload)


def test_duplicate_reference_is_rejected():
    payload = full_payload()
    payload["verses"].append(payload["verses"][0])
    with pytest.raises(ValidationError, match="Duplicate verse reference"):
        validate_arabic_dataset(payload)


def test_import_persists_source_and_surah_counts(tmp_path):
    db = tmp_path / "quran.db"
    initialize_database(db)
    conn = connect(db)
    try:
        assert import_arabic_dataset(conn, full_payload()) == 6236
        conn.commit()
        assert conn.execute("SELECT COUNT(*) FROM verses").fetchone()[0] == 6236
        source = conn.execute(
            "SELECT dataset_key, source_name, license FROM content_sources"
        ).fetchone()
        assert tuple(source) == (
            "test-edition-uthmani-v1", "Unit test fixture",
            "Test-only; not for distribution",
        )
        assert conn.execute(
            "SELECT ayah_count FROM surahs WHERE surah_number=114"
        ).fetchone()[0] == 6
    finally:
        conn.close()


def test_existing_verses_prevent_dataset_mix(tmp_path):
    db = tmp_path / "quran.db"
    initialize_database(db)
    conn = connect(db)
    try:
        conn.execute(
            "INSERT INTO verses (surah_number, ayah_number, arabic_text, search_text) "
            "VALUES (1, 1, 'نص موجود', 'نص موجود')"
        )
        with pytest.raises(DatabaseError, match="already exist"):
            import_arabic_dataset(conn, full_payload())
        assert conn.execute("SELECT COUNT(*) FROM verses").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM content_sources").fetchone()[0] == 0
    finally:
        conn.close()


def test_loader_requires_correct_format_and_metadata(tmp_path):
    path = tmp_path / "invalid.json"
    path.write_text('{"format":"other"}', encoding="utf-8")
    with pytest.raises(ValidationError, match="Unsupported format"):
        load_arabic_file(path)
    payload = full_payload()
    del payload["metadata"]["license"]
    path.write_text(__import__("json").dumps(payload), encoding="utf-8")
    with pytest.raises(ValidationError, match="metadata.license"):
        load_arabic_file(path)
