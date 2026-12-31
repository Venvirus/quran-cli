import sqlite3

import pytest

from quran_cli.quran_foundation import (
    QuranFoundationError,
    _ensure_tables,
    _replace_snapshot,
    get_verse_transliteration,
)


def test_reconstructs_ayah_using_verse_position_not_word_id():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    _ensure_tables(conn)
    _replace_snapshot(conn, [
        {"id": 90, "text": "Allah", "language_name": "english",
         "verse_key": "1:1", "position": 2, "char_type_name": "word"},
        {"id": 12, "text": "Bismi", "language_name": "english",
         "verse_key": "1:1", "position": 1, "char_type_name": "word"},
        {"id": 91, "text": "1", "language_name": "english",
         "verse_key": "1:1", "position": 3, "char_type_name": "end"},
    ])
    assert get_verse_transliteration(conn, 1, 1) == "Bismi Allah"


def test_rejects_non_english_resource_records():
    conn = sqlite3.connect(":memory:")
    _ensure_tables(conn)
    with pytest.raises(QuranFoundationError, match="Expected English"):
        _replace_snapshot(conn, [{
            "id": 1, "text": "Allah", "language_name": "indonesian",
            "verse_key": "1:1", "position": 1, "char_type_name": "word",
        }])


def test_snapshot_validation_is_atomic_before_replace():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    _ensure_tables(conn)
    _replace_snapshot(conn, [{
        "id": 1, "text": "Bismi", "language_name": "english",
        "verse_key": "1:1", "position": 1, "char_type_name": "word",
    }])
    with pytest.raises(QuranFoundationError):
        _replace_snapshot(conn, [
            {"id": 2, "text": "new", "language_name": "english",
             "verse_key": "1:1", "position": 2, "char_type_name": "word"},
            {"id": 3, "text": "", "language_name": "english",
             "verse_key": "1:1", "position": 3, "char_type_name": "word"},
        ])
    assert get_verse_transliteration(conn, 1, 1) == "Bismi"
