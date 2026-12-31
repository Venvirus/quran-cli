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



def test_oauth_scope_defaults_to_existing_transliteration_scope(monkeypatch):
    import urllib.parse
    from quran_cli import quran_foundation as qf

    captured = {}
    def fake_request(url, **kwargs):
        captured["body"] = urllib.parse.parse_qs(kwargs["data"].decode())
        return {"access_token": "test-token"}

    monkeypatch.setattr(qf, "_request_json", fake_request)
    assert qf._get_access_token("id", "secret", "production", 5) == "test-token"
    assert captured["body"]["scope"] == ["content.sync.read"]


def test_oauth_can_request_separate_audio_scope(monkeypatch):
    import urllib.parse
    from quran_cli import quran_foundation as qf

    captured = {}
    def fake_request(url, **kwargs):
        captured["body"] = urllib.parse.parse_qs(kwargs["data"].decode())
        return {"access_token": "audio-token"}

    monkeypatch.setattr(qf, "_request_json", fake_request)
    qf._get_access_token(
        "id", "secret", "production", 5, scope=qf.AUDIO_SCOPE
    )
    assert captured["body"]["scope"] == ["content.audio.read"]


def test_qf_audio_url_resolves_relative_and_protocol_relative_paths(monkeypatch):
    from quran_cli import quran_foundation as qf

    monkeypatch.setattr(
        qf, "_audio_credentials",
        lambda timeout: ("client", qf.BASE_URLS["production"], "token"),
    )
    monkeypatch.setattr(
        qf, "_api_get",
        lambda *args: {"audio_files": [
            {"verse_key": "1:1", "url": "/audio/001001.mp3"},
            {"verse_key": "1:2", "url": "//cdn.example.org/001002.mp3"},
        ]},
    )
    files = qf.fetch_recitation_audio(7, chapter_number=1)
    assert files[0]["url"] == "https://verses.quran.foundation/audio/001001.mp3"
    assert files[1]["url"] == "https://cdn.example.org/001002.mp3"


def test_qf_audio_requires_exactly_one_reference():
    from quran_cli.quran_foundation import QuranFoundationError, fetch_recitation_audio

    with pytest.raises(QuranFoundationError, match="exactly one"):
        fetch_recitation_audio(7)


def test_indexed_transliteration_search_matches_prefix_phrase():
    from quran_cli.quran_foundation import search_transliteration

    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    _ensure_tables(conn)
    _replace_snapshot(conn, [
        {"id": 1, "text": "Bismi", "language_name": "english",
         "verse_key": "1:1", "position": 1, "char_type_name": "word"},
        {"id": 2, "text": "Allahi", "language_name": "english",
         "verse_key": "1:1", "position": 2, "char_type_name": "word"},
        {"id": 3, "text": "Ar-Rahmani", "language_name": "english",
         "verse_key": "1:1", "position": 3, "char_type_name": "word"},
        {"id": 4, "text": "Alhamdu", "language_name": "english",
         "verse_key": "1:2", "position": 1, "char_type_name": "word"},
    ])

    rows = search_transliteration(conn, "ar rahm", 20)
    assert [(row["verse_key"], row["text"]) for row in rows] == [
        ("1:1", "Bismi Allahi Ar-Rahmani")
    ]


def test_indexed_transliteration_search_rejects_invalid_limit():
    from quran_cli.quran_foundation import search_transliteration

    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    _ensure_tables(conn)
    with pytest.raises(QuranFoundationError, match="limit"):
        search_transliteration(conn, "Allah", 0)


def test_indexed_transliteration_search_returns_no_results_for_missing_phrase():
    from quran_cli.quran_foundation import search_transliteration

    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    _ensure_tables(conn)
    _replace_snapshot(conn, [{
        "id": 1, "text": "Bismi", "language_name": "english",
        "verse_key": "1:1", "position": 1, "char_type_name": "word",
    }])
    assert search_transliteration(conn, "missing phrase") == []
