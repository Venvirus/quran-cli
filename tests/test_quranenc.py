import os
import tempfile
import unittest
from unittest.mock import patch

import quranenc


class QuranEncStorageTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tempdir.name, "quran.sqlite3")

    def tearDown(self):
        self.tempdir.cleanup()

    @patch("quranenc.fetch_surah")
    @patch("quranenc.get_translation_metadata")
    def test_sync_and_read_preserve_published_text(self, metadata, fetch):
        metadata.return_value = {
            "key": "english_rwwad",
            "language_iso_code": "en",
            "title": "Rowwad Translation Center",
            "version": "1.0.22",
            "last_update": "test",
        }
        arabic = "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ"
        translation = "In the name of Allah, the Entirely Merciful."
        footnotes = "[1] Published footnote."
        fetch.return_value = [("1", 1, 1, arabic, translation, footnotes)]

        count, saved_metadata = quranenc.sync_translation(
            "english_rwwad", surah=1, db_path=self.db_path
        )
        stored_metadata, rows = quranenc.read_surah(
            "english_rwwad", 1, db_path=self.db_path
        )

        self.assertEqual(count, 1)
        self.assertEqual(saved_metadata["version"], "1.0.22")
        self.assertEqual(stored_metadata, ("Rowwad Translation Center", "1.0.22"))
        self.assertEqual(rows, [(1, arabic, translation, footnotes)])

    def test_unknown_translation_is_not_readable(self):
        with self.assertRaises(quranenc.QuranEncError):
            quranenc.read_surah("missing_translation", 1, db_path=self.db_path)

    def test_surah_range_is_validated_before_api_call(self):
        with self.assertRaises(quranenc.QuranEncError):
            quranenc.fetch_surah("english_rwwad", 115)


if __name__ == "__main__":
    unittest.main()
