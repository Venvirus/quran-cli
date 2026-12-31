import sqlite3

import pytest

from quran_cli import import_quranenc_chichewa as quranenc
from quran_cli.database import ValidationError

from quran_cli.cli import _format_latin_transliteration, main
from quran_cli.database import import_verses, initialize_database, open_database


def prepared_db(tmp_path):
    db = tmp_path / "quran.db"
    initialize_database(db)
    with open_database(db) as conn:
        import_verses(conn, [
            {"surah_number": 1, "ayah_number": 1, "arabic_text": "بِسْمِ اللَّهِ"},
            {"surah_number": 1, "ayah_number": 2, "arabic_text": "الْحَمْدُ لِلَّهِ"},
        ])
        conn.execute(
            """INSERT INTO translations
               (surah_number, ayah_number, language_code, translator, text, source_name)
               VALUES (1, 1, 'nya', 'Test Translator', 'Mawu akudalitseni', 'Test Source')"""
        )
        from quran_cli.quran_foundation import _ensure_tables, _replace_snapshot
        _ensure_tables(conn)
        _replace_snapshot(conn, [
            {"id": 1, "text": "bis'mi", "language_name": "english",
             "verse_key": "1:1", "position": 1, "char_type_name": "word"},
            {"id": 2, "text": "l-lahi", "language_name": "english",
             "verse_key": "1:1", "position": 2, "char_type_name": "word"},
            {"id": 5, "text": "l-raḥmāni", "language_name": "english",
             "verse_key": "1:1", "position": 3, "char_type_name": "word"},
            {"id": 6, "text": "l-raḥīmi", "language_name": "english",
             "verse_key": "1:1", "position": 4, "char_type_name": "word"},
            {"id": 3, "text": "Al-hamdu", "language_name": "english",
             "verse_key": "1:2", "position": 1, "char_type_name": "word"},
            {"id": 4, "text": "Lillahi", "language_name": "english",
             "verse_key": "1:2", "position": 2, "char_type_name": "word"},
        ])
    return db


def test_ui_command_launches_terminal_interface(tmp_path, monkeypatch):
    from quran_cli import tui

    called = []
    monkeypatch.setattr(tui, "run", lambda database: called.append(database) or 0)
    db = tmp_path / "ui.db"

    assert main(["--database", str(db), "ui"]) == 0
    assert called == [str(db)]


def test_init_and_surah_list(tmp_path, capsys):
    db = tmp_path / "new.db"
    assert main(["--database", str(db), "init"]) == 0
    assert main(["--database", str(db), "surah", "list"]) == 0
    output = capsys.readouterr().out
    assert "Database initialized" in output
    assert "114." in output
    assert "Al-Faatiha" in output


def test_read_verse_shows_transliteration_and_chichewa_by_default(tmp_path, capsys):
    db = prepared_db(tmp_path)
    assert main(["--database", str(db), "read", "1:1"]) == 0
    output = capsys.readouterr().out
    assert "1:1" in output
    assert "Transliteration:" not in output
    assert "WHITE  Transliteration" in output
    assert "Bismillaahir Rahmaanir Raheem" in output
    assert "Chichewa:" not in output
    assert "BLUE  Chichewa" in output
    assert "Mawu akudalitseni" in output
    assert "Quran data provided by Quran Foundation." in output
    assert output.count("Quran data provided by Quran Foundation.") == 1


def test_read_colors_transliteration_white_and_chichewa_blue(tmp_path, capsys, monkeypatch):
    db = prepared_db(tmp_path)
    monkeypatch.setenv("QURAN_CLI_COLOR", "always")
    assert main(["--database", str(db), "read", "1:1"]) == 0
    output = capsys.readouterr().out
    white = "\033[97m"
    blue = "\033[38;5;117m"
    assert white + "Bismillaahir Rahmaanir Raheem" in output
    assert blue + "Mawu akudalitseni" in output


def test_fatiha_uses_connected_reading_style():
    expected = {
        "1:1": "Bismillaahir Rahmaanir Raheem",
        "1:2": "Alhamdu lillaahi Rabbil 'aalameen",
        "1:3": "Ar-Rahmaanir-Raheem",
        "1:4": "Maaliki Yawmid-Deen",
        "1:5": "Iyyaaka na'budu wa lyyaaka nasta'een",
        "1:6": "Ihdinas-Siraatal-Mustaqeem",
        "1:7": (
            "Siraatal-lazeena an'amta 'alaihim ghayril-maghdoobi "
            "'alaihim wa lad-daaalleen"
        ),
    }
    for verse_key, rendered in expected.items():
        assert _format_latin_transliteration("provider source words", verse_key) == rendered


def test_read_missing_verse_reports_unavailable(tmp_path, capsys):
    db = prepared_db(tmp_path)
    assert main(["--database", str(db), "read", "2:255"]) == 1
    assert "No cached transliteration" in capsys.readouterr().err


def test_read_surah_defaults_to_chichewa_and_transliteration(tmp_path, capsys):
    db = prepared_db(tmp_path)
    assert main(["--database", str(db), "surah", "read", "1"]) == 0
    output = capsys.readouterr().out
    assert "1:1" in output
    assert "1:2" in output
    assert "Transliteration:" not in output
    assert "Chichewa:" not in output
    assert output.count("WHITE  Transliteration") == 1
    assert output.count("BLUE  Chichewa") == 1
    assert "Mawu akudalitseni" in output


def test_invalid_reference(tmp_path, capsys):
    db = prepared_db(tmp_path)
    assert main(["--database", str(db), "read", "bad-ref"]) == 2
    assert "Invalid reference" in capsys.readouterr().err


def test_search(tmp_path, capsys):
    db = prepared_db(tmp_path)
    assert main(["--database", str(db), "search", "Al-hamdu"]) == 0
    assert "1:2" in capsys.readouterr().out


def test_search_accepts_latin_transliteration(tmp_path, capsys):
    db = prepared_db(tmp_path)
    assert main(["--database", str(db), "search", "Allah"]) == 0
    assert "1:1" in capsys.readouterr().out


def test_search_accepts_hyphenated_ar_rahman(tmp_path, capsys):
    db = tmp_path / "transliteration.db"
    initialize_database(db)
    with open_database(db) as conn:
        import_verses(conn, [
            {"surah_number": 1, "ayah_number": 1,
             "arabic_text": "الرَّحْمَٰنِ"}
        ])
        from quran_cli.quran_foundation import _ensure_tables, _replace_snapshot
        _ensure_tables(conn)
        _replace_snapshot(conn, [{
            "id": 11, "text": "Ar-Rahman", "language_name": "english",
            "verse_key": "1:1", "position": 1, "char_type_name": "word",
        }])
    assert main(["--database", str(db), "search", "Ar-Rahman"]) == 0
    assert "1:1" in capsys.readouterr().out


def test_invalid_search_limit(tmp_path, capsys):
    db = prepared_db(tmp_path)
    assert main(["--database", str(db), "search", "الله", "--limit", "0"]) == 1
    assert "Search limit" in capsys.readouterr().err


def test_translation_list_shows_imported_edition(tmp_path, capsys):
    db = prepared_db(tmp_path)
    assert main(["--database", str(db), "translation", "list"]) == 0
    output = capsys.readouterr().out
    assert "nya" in output
    assert "Test Translator" in output
    assert "Test Source" in output
    assert "1" in output


def test_translation_search_returns_matching_verse(tmp_path, capsys):
    db = prepared_db(tmp_path)
    assert main([
        "--database", str(db), "translation", "search", "akudalitseni",
        "--language", "nya",
    ]) == 0
    output = capsys.readouterr().out
    assert "1:1" in output
    assert "Mawu akudalitseni" in output
    assert "Test Translator" in output


def test_translation_search_no_match_and_invalid_limit(tmp_path, capsys):
    db = prepared_db(tmp_path)
    assert main(["--database", str(db), "translation", "search", "missing"]) == 0
    assert "No matching" in capsys.readouterr().out
    assert main([
        "--database", str(db), "translation", "search", "word", "--limit", "0",
    ]) == 2
    assert "Search limit" in capsys.readouterr().err




def prepared_hadith_db(tmp_path):
    db = prepared_db(tmp_path)

    with open_database(db) as conn:
        conn.execute(
            """
            INSERT INTO hadith_collections
                (collection_key, name, language_code, source_name)
            VALUES ('hadeethenc-en', 'HadeethEnc English', 'en', 'HadeethEnc')
            """
        )
        collection_id = conn.execute(
            "SELECT id FROM hadith_collections WHERE collection_key = ?",
            ("hadeethenc-en",),
        ).fetchone()["id"]

        conn.execute(
            """
            INSERT INTO hadith_entries
                (collection_id, hadith_reference, language_code,
                 text, grading, source_record_id, title,
                 explanation, arabic_text, source_attribution)
            VALUES (?, '1751', 'en', ?, ?, 1751, ?, ?, ?, ?)
            """,
            (
                collection_id,
                "Test Hadith about prayer.",
                "Authentic",
                "The importance of prayer",
                "Prayer is important.",
                "حديث تجريبي",
                "HadeethEnc",
            ),
        )

    return db


def test_hadith_list_shows_imported_collection(tmp_path, capsys):
    db = prepared_hadith_db(tmp_path)

    assert main(["--database", str(db), "hadith", "list"]) == 0

    output = capsys.readouterr().out
    assert "HadeethEnc English" in output
    assert "HadeethEnc" in output
    assert "en" in output


def prepared_hadith_db(tmp_path):
    db = prepared_db(tmp_path)

    with open_database(db) as conn:
        conn.execute(
            """
            INSERT INTO hadith_collections
                (collection_key, name, language_code, source_name)
            VALUES ('hadeethenc-en', 'HadeethEnc English', 'en', 'HadeethEnc')
            """
        )
        collection_id = conn.execute(
            "SELECT id FROM hadith_collections WHERE collection_key = ?",
            ("hadeethenc-en",),
        ).fetchone()["id"]

        conn.execute(
            """
            INSERT INTO hadith_entries
                (collection_id, hadith_reference, language_code,
                 text, grading, source_record_id, title,
                 explanation, arabic_text, source_attribution)
            VALUES (?, '1751', 'en', ?, ?, 1751, ?, ?, ?, ?)
            """,
            (
                collection_id,
                "Test Hadith about prayer.",
                "Authentic",
                "The importance of prayer",
                "Prayer is important.",
                "حديث تجريبي",
                "HadeethEnc",
            ),
        )

    return db


def test_hadith_list_shows_imported_collection(tmp_path, capsys):
    db = prepared_hadith_db(tmp_path)

    assert main(["--database", str(db), "hadith", "list"]) == 0

    output = capsys.readouterr().out
    assert "HadeethEnc English" in output
    assert "HadeethEnc" in output
    assert "en" in output


def test_hadith_read_displays_record_details(tmp_path, capsys):
    db = prepared_hadith_db(tmp_path)

    assert main([
        "--database", str(db), "hadith", "read", "1751"
    ]) == 0

    output = capsys.readouterr().out
    assert "The importance of prayer" in output
    assert "Test Hadith about prayer." in output
    assert "Authentic" in output
    assert "Prayer is important." in output
    assert "HadeethEnc" in output



def test_no_arguments_start_first_run_setup(monkeypatch, capsys):
    from quran_cli import setup

    def fake_install(database, timeout=45.0, *, accept_terms=False):
        return {
            "arabic": 6236,
            "arabic_edition": "Uthmanic Hafs v2.0",
            "arabic_source": "QuranEnc.com",
            "arabic_attribution": "Test Arabic attribution.",
            "chichewa": 6236,
            "chichewa_version": "V1.0.0",
            "hadith": 2328,
            "database": "/tmp/quran-cli-test/quran.db",
        }

    monkeypatch.setattr(setup, "install", fake_install)

    assert main([]) == 0

    output = capsys.readouterr().out
    assert "Starting first-run content setup" in output
    assert "6,236/6,236" in output
    assert "version 1.0.0. Source: QuranEnc.com" in output
    assert "2,328" in output
    assert "Uthmanic Hafs v2.0" in output
    assert "QuranEnc.com" in output
    assert "Test Arabic attribution." in output
    assert "HadeethEnc" in output


def test_setup_handles_sqlite_errors(monkeypatch, capsys):
    from quran_cli import setup

    def fail_install(database, timeout=45.0, *, accept_terms=False):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(setup, "install", fail_install)

    assert main(["setup"]) == 1
    assert "database is locked" in capsys.readouterr().err



def test_translation_header_includes_exact_quranenc_version_line(tmp_path, capsys):
    db = prepared_db(tmp_path)
    with open_database(db) as conn:
        conn.execute(
            """UPDATE translations
               SET translator = 'Khalid Ibrahim Batyala',
                   source_name = 'QuranEnc.com'
               WHERE language_code = 'nya'"""
        )
        conn.execute(
            """INSERT INTO translation_editions
               (language_code, translator, source_name, translation_key,
                version, last_update, title)
               VALUES ('nya', 'Khalid Ibrahim Batyala', 'QuranEnc.com',
                       'chichewa_betala', 'V1.0.0', '2022-04-04',
                       'Chichewa Translation')"""
        )

    assert main([
        "--database", str(db), "read", "1:1", "--language", "nya",
    ]) == 0
    output = capsys.readouterr().out
    assert (
        "Chichewa Translation - Khalid Ibrahim Batyala, "
        "version 1.0.0. Source: QuranEnc.com"
    ) in output




def test_quranenc_metadata_returns_provider_version(monkeypatch):
    monkeypatch.setattr(
        quranenc,
        "_request_json",
        lambda url, timeout: {
            "translations": [{
                "key": "chichewa_betala",
                "version": "V1.0.0",
                "last_update": 1649030400,
                "title": "Chichewa Translation",
            }]
        },
    )

    metadata = quranenc.fetch_metadata()

    assert metadata["version"] == "V1.0.0"
    assert metadata["last_update"] == 1649030400


def test_quranenc_metadata_rejects_missing_provider_version(monkeypatch):
    monkeypatch.setattr(
        quranenc,
        "_request_json",
        lambda url, timeout: {"translations": []},
    )

    with pytest.raises(ValidationError, match="version metadata"):
        quranenc.fetch_metadata()
