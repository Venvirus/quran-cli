from __future__ import annotations

import pytest

from quran_cli.database import connect, initialize_database, ValidationError
from quran_cli.import_quranenc_chichewa import (
    EXPECTED_AYAH_COUNTS,
    LANGUAGE_CODE,
    SOURCE_NAME,
    TRANSLATOR,
    fetch_metadata,
    import_quranenc_translation,
    validate_complete_dataset,
    validate_surah_payload,
)


def complete_rows():
    return [
        {
            "surah_number": surah,
            "ayah_number": ayah,
            "text": f" Chichewa verse {surah}:{ayah} ",
            "footnotes": f"Footnote {surah}:{ayah}",
        }
        for surah, count in enumerate(EXPECTED_AYAH_COUNTS, 1)
        for ayah in range(1, count + 1)
    ]



def valid_surah_one_payload():
    return {
        "result": [
            {
                "sura": "1",
                "aya": str(ayah),
                "translation": f"text {ayah}",
                "footnotes": "",
            }
            for ayah in range(1, 8)
        ]
    }


def test_fetch_metadata_uses_catalogue_metadata(monkeypatch):
    payload = {
        "translations": [
            {
                "key": "chichewa_betala",
                "version": "V2.0.0",
                "last_update": "2026-01-15",
                "title": "Chichewa Translation",
            }
        ]
    }

    def fake_request(url, timeout):
        return payload

    monkeypatch.setattr(
        "quran_cli.import_quranenc_chichewa._request_json",
        fake_request,
    )

    assert fetch_metadata() == {
        "version": "V2.0.0",
        "last_update": "2026-01-15",
        "title": "Chichewa Translation",
    }


def test_fetch_metadata_uses_fallback_when_catalogue_omits_translation(monkeypatch):
    requested_urls = []

    def fake_request(url, timeout):
        requested_urls.append(url)

        if "translations/list/" in url:
            return {"translations": []}

        return valid_surah_one_payload()

    monkeypatch.setattr(
        "quran_cli.import_quranenc_chichewa._request_json",
        fake_request,
    )

    assert fetch_metadata() == {
        "version": "unknown",
        "last_update": None,
        "title": "Chichewa Translation",
    }

    assert requested_urls == [
        "https://quranenc.com/api/v1/translations/list/?localization=en",
        "https://quranenc.com/api/v1/translation/sura/chichewa_betala/1",
    ]


def test_fetch_metadata_rejects_malformed_catalogue(monkeypatch):
    def fake_request(url, timeout):
        return {"unexpected": []}

    monkeypatch.setattr(
        "quran_cli.import_quranenc_chichewa._request_json",
        fake_request,
    )

    with pytest.raises(ValidationError, match="translations"):
        fetch_metadata()


def test_fetch_metadata_rejects_missing_version(monkeypatch):
    payload = {
        "translations": [
            {
                "key": "chichewa_betala",
                "last_update": "2026-01-15",
                "title": "Chichewa Translation",
            }
        ]
    }

    def fake_request(url, timeout):
        return payload

    monkeypatch.setattr(
        "quran_cli.import_quranenc_chichewa._request_json",
        fake_request,
    )

    with pytest.raises(ValidationError, match="version"):
        fetch_metadata()


def test_fetch_metadata_rejects_duplicate_catalogue_entries(monkeypatch):
    edition = {
        "key": "chichewa_betala",
        "version": "V2.0.0",
        "last_update": "2026-01-15",
        "title": "Chichewa Translation",
    }

    def fake_request(url, timeout):
        return {"translations": [edition, edition.copy()]}

    monkeypatch.setattr(
        "quran_cli.import_quranenc_chichewa._request_json",
        fake_request,
    )

    with pytest.raises(ValidationError, match="multiple"):
        fetch_metadata()


def test_fetch_metadata_rejects_invalid_fallback_endpoint(monkeypatch):
    def fake_request(url, timeout):
        if "translations/list/" in url:
            return {"translations": []}
        return {"result": []}

    monkeypatch.setattr(
        "quran_cli.import_quranenc_chichewa._request_json",
        fake_request,
    )

    with pytest.raises(ValidationError):
        fetch_metadata()


def test_expected_reference_set_is_6236():
    rows = complete_rows()
    assert len(rows) == 6236
    validate_complete_dataset(rows)


def test_complete_validator_rejects_missing_reference():
    rows = complete_rows()
    rows.pop()
    with pytest.raises(ValidationError, match="not a complete"):
        validate_complete_dataset(rows)


def test_complete_validator_rejects_duplicate_reference():
    rows = complete_rows()
    rows[-1] = dict(rows[0])
    with pytest.raises(ValidationError, match="not a complete"):
        validate_complete_dataset(rows)


def test_surah_payload_preserves_translation_and_footnotes_verbatim():
    payload = {
        "result": [
            {"sura": "1", "aya": "1", "translation": "  Chichewa text  ",
             "footnotes": " note [1] "}
        ] + [
            {"sura": "1", "aya": str(ayah), "translation": f"text {ayah}",
             "footnotes": ""}
            for ayah in range(2, 8)
        ]
    }
    rows = validate_surah_payload(1, payload)
    assert rows[0]["text"] == "  Chichewa text  "
    assert rows[0]["footnotes"] == " note [1] "


def test_surah_payload_rejects_wrong_surah_or_incomplete_numbering():
    payload = {"result": [
        {"sura": "2", "aya": str(ayah), "translation": "text", "footnotes": ""}
        for ayah in range(1, 8)
    ]}
    with pytest.raises(ValidationError, match="while requesting"):
        validate_surah_payload(1, payload)


def test_import_writes_all_translation_and_footnote_rows_without_text_changes(tmp_path):
    database = tmp_path / "quran.db"
    initialize_database(database)
    conn = connect(database)
    try:
        conn.executemany(
            "INSERT INTO verses (surah_number, ayah_number, arabic_text, search_text) "
            "VALUES (?, ?, ?, ?)",
            [
                (surah, ayah, "Arabic", "Arabic")
                for surah, count in enumerate(EXPECTED_AYAH_COUNTS, 1)
                for ayah in range(1, count + 1)
            ],
        )
        rows = complete_rows()
        count = import_quranenc_translation(
            conn,
            {"version": "V1.0.0", "last_update": "2022-04-04",
             "title": "Chichewa Translation"},
            rows,
        )
        assert count == 6236
        translation = conn.execute(
            """SELECT text FROM translations
               WHERE surah_number=1 AND ayah_number=1 AND language_code=?""",
            (LANGUAGE_CODE,),
        ).fetchone()
        assert translation["text"] == " Chichewa verse 1:1 "
        footnote = conn.execute(
            """SELECT tf.footnotes FROM translation_footnotes tf
               JOIN translations t ON t.id=tf.translation_id
               WHERE t.surah_number=1 AND t.ayah_number=1
                 AND t.language_code=? AND t.translator=? AND t.source_name=?""",
            (LANGUAGE_CODE, TRANSLATOR, SOURCE_NAME),
        ).fetchone()
        assert footnote["footnotes"] == "Footnote 1:1"
        assert conn.execute("SELECT COUNT(*) FROM translations").fetchone()[0] == 6236
        assert conn.execute("SELECT COUNT(*) FROM translation_footnotes").fetchone()[0] == 6236
        edition = conn.execute("SELECT version FROM translation_editions").fetchone()
        assert edition["version"] == "V1.0.0"
        conn.commit()
    finally:
        conn.close()


def test_import_rejects_missing_local_arabic_without_partial_write(tmp_path):
    database = tmp_path / "quran.db"
    initialize_database(database)
    conn = connect(database)
    try:
        with pytest.raises(ValidationError, match="missing 6236 required references"):
            import_quranenc_translation(
                conn, {"version": "V1.0.0"}, complete_rows()
            )
        assert conn.execute("SELECT COUNT(*) FROM translations").fetchone()[0] == 0
    finally:
        conn.close()
