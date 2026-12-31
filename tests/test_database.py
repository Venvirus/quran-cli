import sqlite3
import tempfile
import unittest
from pathlib import Path

from quran_cli.database import (
    DuplicateVerseError,
    ValidationError,
    get_surah_verses,
    get_verse,
    import_verses,
    initialize_database,
    open_database,
    search_verses,
)


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "quran.db"
        initialize_database(self.db_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_initialization_is_repeatable_and_seeds_complete_surah_metadata(self):
        initialize_database(self.db_path)
        with open_database(self.db_path) as conn:
            rows = conn.execute("""
                SELECT surah_number, name_english, name_arabic,
                       revelation_place, ayah_count
                FROM surahs
                ORDER BY surah_number
            """).fetchall()

        self.assertEqual(len(rows), 114)
        self.assertTrue(all(
            row["name_english"] and row["name_arabic"]
            and row["revelation_place"] and row["ayah_count"]
            for row in rows
        ))
        self.assertEqual(sum(row["ayah_count"] for row in rows), 6236)
        self.assertEqual(
            (rows[0]["name_english"], rows[0]["name_arabic"],
             rows[0]["revelation_place"], rows[0]["ayah_count"]),
            ("Al-Faatiha", "الفاتحة", "Meccan", 7),
        )
        self.assertEqual(
            (rows[2]["name_english"], rows[2]["name_arabic"]),
            ("Aal-i-Imraan", "آل عمران"),
        )
        self.assertEqual(
            (rows[-1]["name_english"], rows[-1]["name_arabic"],
             rows[-1]["revelation_place"], rows[-1]["ayah_count"]),
            ("An-Naas", "الناس", "Meccan", 6),
        )

    def test_import_and_read_verse(self):
        with open_database(self.db_path) as conn:
            inserted = import_verses(conn, [
                {"surah_number": 1, "ayah_number": 1, "arabic_text": "بِسْمِ اللَّهِ"}
            ])
            verse = get_verse(conn, 1, 1)
        self.assertEqual(inserted, 1)
        self.assertEqual(verse["arabic_text"], "بِسْمِ اللَّهِ")

    def test_import_is_atomic_when_a_verse_already_exists(self):
        with open_database(self.db_path) as conn:
            import_verses(conn, [
                {"surah_number": 1, "ayah_number": 1, "arabic_text": "النص الأول"}
            ])
        with self.assertRaises(DuplicateVerseError):
            with open_database(self.db_path) as conn:
                import_verses(conn, [
                    {"surah_number": 1, "ayah_number": 2, "arabic_text": "نص جديد"},
                    {"surah_number": 1, "ayah_number": 1, "arabic_text": "محاولة استبدال"},
                ])
        with open_database(self.db_path) as conn:
            self.assertIsNone(get_verse(conn, 1, 2))
            self.assertEqual(get_verse(conn, 1, 1)["arabic_text"], "النص الأول")

    def test_invalid_batch_is_rejected_before_insert(self):
        with self.assertRaises(ValidationError):
            with open_database(self.db_path) as conn:
                import_verses(conn, [
                    {"surah_number": 1, "ayah_number": 1, "arabic_text": "صحيح"},
                    {"surah_number": 115, "ayah_number": 1, "arabic_text": "غير صحيح"},
                ])
        with open_database(self.db_path) as conn:
            self.assertEqual(get_surah_verses(conn, 1), [])

    def test_verse_search_uses_fts_index(self):
        with open_database(self.db_path) as conn:
            import_verses(conn, [
                {"surah_number": 1, "ayah_number": 1, "arabic_text": "الحمد لله رب العالمين"}
            ])
            rows = search_verses(conn, "الحمد")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["surah_number"], 1)

    def test_latin_transliteration_search_finds_allah(self):
        with open_database(self.db_path) as conn:
            import_verses(conn, [
                {"surah_number": 1, "ayah_number": 1,
                 "arabic_text": "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ"}
            ])
            rows = search_verses(conn, "Allah")
        self.assertEqual(
            [(row["surah_number"], row["ayah_number"]) for row in rows],
            [(1, 1)],
        )

    def test_latin_transliteration_search_accepts_ar_rahman_variants(self):
        with open_database(self.db_path) as conn:
            import_verses(conn, [
                {"surah_number": 1, "ayah_number": 1,
                 "arabic_text": "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ"}
            ])
            hyphenated = search_verses(conn, "Ar-Rahman")
            spaced = search_verses(conn, "Ar Rahman")
        self.assertEqual(len(hyphenated), 1)
        self.assertEqual(len(spaced), 1)
        self.assertEqual(hyphenated[0]["ayah_number"], 1)
        self.assertEqual(spaced[0]["ayah_number"], 1)

    def test_arabic_search_ignores_harakat_and_preserves_source_text(self):
        original = "الْحَمْدُ لِلَّهِ"
        with open_database(self.db_path) as conn:
            import_verses(conn, [
                {"surah_number": 1, "ayah_number": 1, "arabic_text": original}
            ])
            rows = search_verses(conn, "الحمد")
            verse = get_verse(conn, 1, 1)
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["surah_number"], rows[0]["ayah_number"]), (1, 1))
        self.assertEqual(verse["arabic_text"], original)


    def test_v2_database_migrates_to_version_4(self):
        legacy_path = Path(self.temp_dir.name) / "legacy-v2.db"
        conn = sqlite3.connect(legacy_path)

        conn.execute("""
            CREATE TABLE hadith_collections (
                id INTEGER PRIMARY KEY,
                collection_key TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                language_code TEXT,
                source_name TEXT NOT NULL,
                source_url TEXT,
                license TEXT,
                attribution TEXT
            )
        """)

        conn.execute("""
            CREATE TABLE hadith_entries (
                id INTEGER PRIMARY KEY,
                collection_id INTEGER NOT NULL REFERENCES hadith_collections(id),
                hadith_reference TEXT NOT NULL,
                language_code TEXT NOT NULL,
                narrator TEXT,
                text TEXT NOT NULL,
                grading TEXT,
                source_url TEXT,
                UNIQUE (collection_id, hadith_reference, language_code)
            )
        """)

        conn.execute("PRAGMA user_version = 2")
        conn.commit()
        conn.close()

        initialize_database(legacy_path)

        with open_database(legacy_path) as conn:
            version = conn.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            source_table = conn.execute("""
                SELECT name FROM sqlite_master
                WHERE type='table' AND name='content_sources'
            """).fetchone()

            categories_table = conn.execute("""
                SELECT name FROM sqlite_master
                WHERE type='table' AND name='hadith_categories'
            """).fetchone()

            category_entries_table = conn.execute("""
                SELECT name FROM sqlite_master
                WHERE type='table' AND name='hadith_category_entries'
            """).fetchone()

            columns = {
                row["name"]
                for row in conn.execute(
                    "PRAGMA table_info(hadith_entries)"
                ).fetchall()
            }

        self.assertEqual(version, 4)
        self.assertIsNotNone(source_table)
        self.assertIsNotNone(categories_table)
        self.assertIsNotNone(category_entries_table)

        expected_columns = {
            "source_record_id",
            "title",
            "explanation",
            "hints",
            "arabic_text",
            "source_attribution",
            "original_order",
            "ar_version",
        }
        self.assertTrue(expected_columns.issubset(columns))

    def test_import_preserves_exact_source_text(self):
        original = "  الْحَمْدُ لِلَّهِ  "
        with open_database(self.db_path) as conn:
            import_verses(conn, [
                {"surah_number": 1, "ayah_number": 1, "arabic_text": original}
            ])
            verse = get_verse(conn, 1, 1)
        self.assertEqual(verse["arabic_text"], original)

    def test_memory_database_supported(self):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.close()


if __name__ == "__main__":
    unittest.main()
