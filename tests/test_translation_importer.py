"""Tests for the source-attributed translation JSON importer."""
import json

import pytest

from quran_cli.database import connect, initialize_database, import_verses
from quran_cli.import_translation import import_translation, load_translation_file
from quran_cli.database import DatabaseError, ValidationError


def prepared_database(tmp_path):
    path = tmp_path / "quran.db"
    initialize_database(path)
    conn = connect(path)
    import_verses(conn, [
        {"surah_number": 1, "ayah_number": 1, "arabic_text": "verified Arabic text"},
        {"surah_number": 1, "ayah_number": 2, "arabic_text": "verified Arabic text"},
    ])
    conn.commit()
    return conn


def payload():
    return {
        "format": "quran-cli.translation",
        "format_version": 1,
        "metadata": {
            "language_code": "nya",
            "translator": "Example translator",
            "source_name": "Example authorized source",
            "source_url": "https://example.org/dataset",
            "license": "Verify before redistribution",
            "attribution": "Example attribution",
        },
        "verses": [
            {"surah_number": 1, "ayah_number": 1, "text": "Example translation text"},
            {"surah_number": 1, "ayah_number": 2, "text": "Another example translation"},
        ],
    }


def test_import_translation_and_metadata(tmp_path):
    conn = prepared_database(tmp_path)
    try:
        assert import_translation(conn, payload()) == 2
        row = conn.execute(
            "SELECT language_code, translator, text, source_name, license "
            "FROM translations WHERE surah_number=1 AND ayah_number=1"
        ).fetchone()
        assert tuple(row) == (
            "nya", "Example translator", "Example translation text",
            "Example authorized source", "Verify before redistribution",
        )
    finally:
        conn.close()


def test_missing_arabic_reference_rejects_whole_import(tmp_path):
    conn = prepared_database(tmp_path)
    data = payload()
    data["verses"].append(
        {"surah_number": 2, "ayah_number": 1, "text": "Must not be imported"}
    )
    try:
        with pytest.raises(ValidationError, match="no imported Arabic verse"):
            import_translation(conn, data)
        assert conn.execute("SELECT COUNT(*) FROM translations").fetchone()[0] == 0
    finally:
        conn.close()


def test_duplicate_batch_reference_rejected(tmp_path):
    conn = prepared_database(tmp_path)
    data = payload()
    data["verses"].append(data["verses"][0])
    try:
        with pytest.raises(ValidationError, match="Duplicate translation verse"):
            import_translation(conn, data)
        assert conn.execute("SELECT COUNT(*) FROM translations").fetchone()[0] == 0
    finally:
        conn.close()


def test_existing_translation_is_not_overwritten(tmp_path):
    conn = prepared_database(tmp_path)
    try:
        import_translation(conn, payload())
        conn.commit()
        with pytest.raises(DatabaseError, match="already exists"):
            import_translation(conn, payload())
        assert conn.execute("SELECT COUNT(*) FROM translations").fetchone()[0] == 2
    finally:
        conn.close()


def test_loader_rejects_wrong_format(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"format": "unknown"}), encoding="utf-8")
    with pytest.raises(ValidationError, match="Unsupported format"):
        load_translation_file(path)


def test_loader_accepts_valid_document(tmp_path):
    path = tmp_path / "translation.json"
    path.write_text(json.dumps(payload()), encoding="utf-8")
    assert load_translation_file(path)["metadata"]["language_code"] == "nya"
