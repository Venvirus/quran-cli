import io
import sqlite3
from pathlib import Path

import pytest

from quran_cli import setup
from quran_cli.database import connect, initialize_database


class TTYInput(io.StringIO):
    def isatty(self):
        return True


def test_terms_are_skipped_when_explicitly_accepted(monkeypatch):
    monkeypatch.setattr(
        "builtins.input",
        lambda prompt: pytest.fail("input should not be requested"),
    )
    setup._confirm_content_terms(True)


def test_noninteractive_setup_requires_explicit_terms_flag(monkeypatch):
    monkeypatch.setattr(setup.sys, "stdin", io.StringIO(""))
    with pytest.raises(setup.ValidationError, match="--accept-content-terms"):
        setup._confirm_content_terms(False)


def test_interactive_terms_prompt_accepts_yes(monkeypatch, capsys):
    monkeypatch.setattr(setup.sys, "stdin", TTYInput(""))
    monkeypatch.setattr("builtins.input", lambda prompt: "yes")

    setup._confirm_content_terms(False)

    output = capsys.readouterr().out
    assert "Tanzil Project" in output
    assert "QuranEnc" in output
    assert "HadeethEnc" in output


def test_interactive_terms_prompt_cancels_by_default(monkeypatch):
    monkeypatch.setattr(setup.sys, "stdin", TTYInput(""))
    monkeypatch.setattr("builtins.input", lambda prompt: "no")

    with pytest.raises(setup.ValidationError, match="Setup cancelled"):
        setup._confirm_content_terms(False)


def test_arabic_source_lookup_ignores_non_uthmani_sources(tmp_path):
    db = tmp_path / "sources.db"
    initialize_database(db)
    conn = connect(db)
    try:
        conn.execute(
            """INSERT INTO content_sources
               (dataset_key, edition, source_name, source_url,
                license, attribution, text_type)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                "translation-test", "Translation v1", "Test translation",
                "https://example.invalid/translation", "Test",
                "Translation attribution", "translation",
            ),
        )
        conn.execute(
            """INSERT INTO content_sources
               (dataset_key, edition, source_name, source_url,
                license, attribution, text_type)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                "tanzil-test", "Tanzil Uthmani", "Tanzil",
                "https://tanzil.net", "Test",
                "Tanzil attribution", "uthmani",
            ),
        )
        conn.commit()

        source = setup._get_arabic_source(conn)
        assert source["dataset_key"] == "tanzil-test"
        assert source["source_name"] == "Tanzil"
    finally:
        conn.close()


def test_incomplete_existing_arabic_database_is_preserved(tmp_path):
    db = tmp_path / "incomplete.db"
    initialize_database(db)

    conn = connect(db)
    try:
        conn.execute(
            """INSERT INTO verses
               (surah_number, ayah_number, arabic_text, search_text)
               VALUES (1, 1, 'نص موجود', 'نص موجود')"""
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(setup.ValidationError, match="not 6,236"):
        setup.install(db, accept_terms=True)

    conn = connect(db)
    try:
        rows = conn.execute(
            "SELECT surah_number, ayah_number, arabic_text FROM verses"
        ).fetchall()
        assert len(rows) == 1
        assert tuple(rows[0]) == (1, 1, "نص موجود")
        assert conn.execute(
            "SELECT COUNT(*) FROM content_sources"
        ).fetchone()[0] == 0
    finally:
        conn.close()


def test_arabic_source_lookup_rejects_ambiguous_uthmani_sources(tmp_path):
    db = tmp_path / "ambiguous-sources.db"
    initialize_database(db)
    conn = connect(db)

    try:
        for dataset_key, edition, source_name in (
            ("tanzil-test", "Tanzil Uthmani", "Tanzil"),
            ("hafs-test", "Hafs v20", "QuranEnc"),
        ):
            conn.execute(
                """INSERT INTO content_sources
                   (dataset_key, edition, source_name, source_url,
                    license, attribution, text_type)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    dataset_key,
                    edition,
                    source_name,
                    "https://example.invalid",
                    "Test",
                    "Test attribution",
                    "uthmani",
                ),
            )

        conn.commit()
        assert setup._get_arabic_source(conn) is None
    finally:
        conn.close()


def _mock_first_run_downloads(monkeypatch, tmp_path):
    """Provide complete synthetic datasets without accessing the network."""
    from quran_cli.import_arabic import EXPECTED_AYAH_COUNTS

    arabic_payload = {
        "format": "quran-cli.arabic",
        "format_version": 1,
        "metadata": {
            "dataset_key": setup.HAFS_DATASET_KEY,
            "edition": "Uthmanic Hafs v2.0",
            "source_name": "QuranEnc.com",
            "source_url": "https://quranenc.com/en/home/api/",
            "license": "Test fixture license",
            "attribution": "Test QuranEnc attribution",
            "text_type": "uthmani",
        },
        "verses": [
            {
                "surah_number": surah,
                "ayah_number": ayah,
                "arabic_text": "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ",
            }
            for surah, count in enumerate(EXPECTED_AYAH_COUNTS, start=1)
            for ayah in range(1, count + 1)
        ],
    }

    translation_verses = [
        {
            "surah_number": surah,
            "ayah_number": ayah,
            "text": f"Chichewa test translation {surah}:{ayah}",
            "footnotes": "",
        }
        for surah, count in enumerate(EXPECTED_AYAH_COUNTS, start=1)
        for ayah in range(1, count + 1)
    ]

    monkeypatch.setattr(
        setup,
        "parse_hafs_archive",
        lambda archive: (
            arabic_payload,
            {
                "Hafs_20.ttf": b"synthetic-test-ttf",
                "Hafs_20.woff2": b"synthetic-test-woff2",
            },
        ),
    )

    monkeypatch.setattr(
        setup,
        "fetch_complete_dataset",
        lambda timeout=30.0: (
            {
                "version": "1.0.0",
                "last_update": "2026-01-01",
                "title": "Chichewa Translation",
            },
            translation_verses,
        ),
    )

    def fake_download(url, *, data=None, timeout=45.0):
        if url == setup.HAFS_ARCHIVE_URL:
            return b"synthetic-hafs-archive"
        if url == setup.HADEETH_DOWNLOAD_URL:
            return b"synthetic-hadeethenc-archive"
        raise AssertionError(f"Unexpected network URL: {url}")

    monkeypatch.setattr(setup, "_download", fake_download)

    def fake_extract_sqlite(archive_bytes, destination):
        destination = Path(destination)

        source = sqlite3.connect(destination)
        try:
            source.executescript(
                """
                CREATE TABLE hadeeths (
                    id INTEGER PRIMARY KEY,
                    title TEXT NOT NULL,
                    hadeeth TEXT NOT NULL,
                    explanation TEXT NOT NULL,
                    hints TEXT,
                    hadeeth_ar TEXT NOT NULL,
                    grade TEXT NOT NULL,
                    attribution TEXT NOT NULL,
                    tarteeb INTEGER NOT NULL,
                    ar_version INTEGER NOT NULL
                );

                CREATE TABLE categories (
                    id INTEGER PRIMARY KEY,
                    title TEXT NOT NULL,
                    num INTEGER NOT NULL,
                    parent_id INTEGER NOT NULL
                );

                CREATE TABLE category_hadeeth (
                    category_id INTEGER NOT NULL,
                    hadeeth_id INTEGER NOT NULL
                );

                INSERT INTO hadeeths VALUES (
                    1,
                    'Test Hadith',
                    'Synthetic English Hadith text.',
                    'Synthetic explanation.',
                    '',
                    'نص الحديث',
                    'Sahih',
                    'HadeethEnc test attribution',
                    1,
                    1
                );

                INSERT INTO categories VALUES (
                    1, 'Test category', 1, 0
                );

                INSERT INTO category_hadeeth VALUES (1, 1);
                """
            )
            source.commit()
        finally:
            source.close()

        return destination

    monkeypatch.setattr(setup, "_extract_sqlite", fake_extract_sqlite)


def test_first_run_setup_imports_all_datasets(tmp_path, monkeypatch):
    db = tmp_path / "fresh-quran.db"
    _mock_first_run_downloads(monkeypatch, tmp_path)

    result = setup.install(db, accept_terms=True)

    assert result["arabic"] == 6236
    assert result["arabic_edition"] == "Uthmanic Hafs v2.0"
    assert result["arabic_source"] == "QuranEnc.com"
    assert result["arabic_attribution"] == "Test QuranEnc attribution"
    assert result["chichewa"] == 6236
    assert result["chichewa_version"] == "1.0.0"
    assert result["hadith"] == 1

    conn = connect(db)
    try:
        assert conn.execute(
            "SELECT COUNT(*) FROM verses"
        ).fetchone()[0] == 6236

        assert conn.execute(
            """SELECT COUNT(*) FROM translations
               WHERE language_code='nya'"""
        ).fetchone()[0] == 6236

        assert conn.execute(
            "SELECT COUNT(*) FROM hadith_entries"
        ).fetchone()[0] == 1

        assert conn.execute(
            "SELECT COUNT(*) FROM hadith_categories"
        ).fetchone()[0] == 1

        assert conn.execute(
            "SELECT COUNT(*) FROM hadith_category_entries"
        ).fetchone()[0] == 1

        sources = {
            row["dataset_key"]
            for row in conn.execute(
                "SELECT dataset_key FROM content_sources"
            )
        }

        assert setup.HAFS_DATASET_KEY in sources
        assert "hadeethenc-en" in sources

        edition = conn.execute(
            """SELECT version FROM translation_editions
               WHERE language_code='nya'"""
        ).fetchone()

        assert edition["version"] == "1.0.0"

        assert conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0] == "ok"

        assert not conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()
    finally:
        conn.close()

    font_dir = tmp_path / "quran-cli-assets" / "fonts"

    assert (font_dir / "Hafs_20.ttf").read_bytes() == b"synthetic-test-ttf"
    assert (font_dir / "Hafs_20.woff2").read_bytes() == b"synthetic-test-woff2"


def test_first_run_setup_rolls_back_all_datasets_on_failure(
    tmp_path, monkeypatch
):
    db = tmp_path / "failed-quran.db"
    _mock_first_run_downloads(monkeypatch, tmp_path)

    original_import = setup.import_hadeethenc

    def import_then_fail(target, source):
        original_import(target, source)
        raise RuntimeError("forced integration-test failure")

    monkeypatch.setattr(
        setup, "import_hadeethenc", import_then_fail
    )

    with pytest.raises(RuntimeError, match="forced integration-test failure"):
        setup.install(db, accept_terms=True)

    conn = connect(db)
    try:
        for table in (
            "verses",
            "translations",
            "hadith_entries",
            "hadith_collections",
            "hadith_categories",
            "hadith_category_entries",
            "content_sources",
        ):
            count = conn.execute(
                f'SELECT COUNT(*) FROM "{table}"'
            ).fetchone()[0]
            assert count == 0, f"{table} was not rolled back: {count} rows"

        assert conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0] == "ok"
    finally:
        conn.close()

    font_dir = tmp_path / "quran-cli-assets" / "fonts"
    assert not font_dir.exists()
