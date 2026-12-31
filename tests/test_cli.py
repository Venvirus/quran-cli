import sqlite3

from quran_cli.cli import main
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
    return db


def test_init_and_surah_list(tmp_path, capsys):
    db = tmp_path / "new.db"
    assert main(["--database", str(db), "init"]) == 0
    assert main(["--database", str(db), "surah", "list"]) == 0
    output = capsys.readouterr().out
    assert "Database initialized" in output
    assert "114." in output
    assert "Al-Faatiha" in output
    assert "الفاتحة" in output


def test_read_verse_and_translation(tmp_path, capsys):
    db = prepared_db(tmp_path)
    assert main(["--database", str(db), "read", "1:1", "--language", "nya"]) == 0
    output = capsys.readouterr().out
    assert "1:1" in output
    assert "بِسْمِ اللَّهِ" in output
    assert "Mawu akudalitseni" in output


def test_read_missing_verse_reports_unavailable(tmp_path, capsys):
    db = prepared_db(tmp_path)
    assert main(["--database", str(db), "read", "2:255"]) == 1
    assert "not available" in capsys.readouterr().out


def test_read_surah(tmp_path, capsys):
    db = prepared_db(tmp_path)
    assert main(["--database", str(db), "surah", "read", "1"]) == 0
    output = capsys.readouterr().out
    assert "1:1" in output
    assert "1:2" in output


def test_invalid_reference(tmp_path, capsys):
    db = prepared_db(tmp_path)
    assert main(["--database", str(db), "read", "bad-ref"]) == 2
    assert "Invalid reference" in capsys.readouterr().err


def test_search(tmp_path, capsys):
    db = prepared_db(tmp_path)
    assert main(["--database", str(db), "search", "الحمد"]) == 0
    assert "1:2" in capsys.readouterr().out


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
    assert "حديث تجريبي" in output
    assert "HadeethEnc" in output
