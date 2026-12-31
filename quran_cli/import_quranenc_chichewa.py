"""Download, validate, and import the QuranEnc Chichewa translation.

The API payload is treated as source content: translation and footnote strings
are stored unchanged. The adapter validates the complete 6,236-ayah reference
set before making any database changes.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from typing import Any

from .database import DatabaseError, ValidationError, connect, initialize_database

TRANSLATION_KEY = "chichewa_betala"
LANGUAGE_CODE = "nya"
TRANSLATOR = "Khalid Ibrahim Batyala"
SOURCE_NAME = "QuranEnc.com"
SOURCE_URL = "https://quranenc.com/en/browse/chichewa_betala"
API_BASE = "https://quranenc.com/api/v1"

FALLBACK_VERSION = "unknown"
FALLBACK_LAST_UPDATE = None
FALLBACK_TITLE = "Chichewa Translation"
ATTRIBUTION = (
    "Translation of the meanings of the Noble Quran: Chichewa translation "
    "by Khalid Ibrahim Batyala. Published by QuranEnc.com. "
    "Source: https://quranenc.com/en/browse/chichewa_betala"
)
EXPECTED_AYAH_COUNTS = (
    7, 286, 200, 176, 120, 165, 206, 75, 129, 109, 123, 111, 43, 52, 99,
    128, 111, 110, 98, 135, 112, 78, 118, 64, 77, 227, 93, 88, 69, 60,
    34, 30, 73, 54, 45, 83, 182, 88, 75, 85, 54, 53, 89, 59, 37, 35,
    38, 29, 18, 45, 60, 49, 62, 55, 78, 96, 29, 22, 24, 13, 14, 11,
    11, 18, 12, 12, 30, 52, 52, 44, 28, 28, 20, 56, 40, 31, 50, 40,
    46, 42, 29, 19, 36, 25, 22, 17, 19, 26, 30, 20, 15, 21, 11, 8,
    8, 19, 5, 8, 8, 11, 11, 8, 3, 9, 5, 4, 7, 3, 6, 3, 5, 4, 5, 6,
)


def _request_json(url: str, timeout: float = 30.0, attempts: int = 3) -> Any:
    """GET JSON with a bounded timeout and retries for transient failures."""
    headers = {
        "Accept": "application/json",
        "User-Agent": "quran-cli/0.1 (+https://github.com/Venvirus/quran-cli)",
    }
    last_error: Exception | None = None
    for attempt in range(attempts):
        request = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                if response.status != 200:
                    raise ValidationError(f"QuranEnc returned HTTP {response.status}: {url}")
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
            if attempt + 1 < attempts:
                time.sleep(1.0 * (attempt + 1))
    raise DatabaseError(f"Unable to retrieve valid JSON from QuranEnc: {last_error}")


def fetch_metadata(timeout: float = 30.0) -> dict[str, Any]:
    """Fetch catalogue metadata or verify the direct Chichewa API endpoint."""
    url = f"{API_BASE}/translations/list/?localization=en"
    payload = _request_json(url, timeout=timeout)

    editions = payload.get("translations") if isinstance(payload, dict) else None
    if not isinstance(editions, list):
        raise ValidationError(
            "QuranEnc translation-list response has no translations array."
        )

    matches = [
        item for item in editions
        if isinstance(item, dict) and item.get("key") == TRANSLATION_KEY
    ]

    if len(matches) > 1:
        raise ValidationError(
            f"QuranEnc catalogue contains multiple editions named {TRANSLATION_KEY}."
        )

    if len(matches) == 1:
        edition = matches[0]
        version = edition.get("version")

        if not isinstance(version, str) or not version.strip():
            raise ValidationError(
                "QuranEnc did not provide a non-empty edition version."
            )

        return {
            "version": version,
            "last_update": edition.get("last_update"),
            "title": edition.get("title") or FALLBACK_TITLE,
        }

    # The catalogue does not list this edition.
    # Verify the actual Chichewa translation endpoint before proceeding.
    probe_url = f"{API_BASE}/translation/sura/{TRANSLATION_KEY}/1"
    probe_payload = _request_json(probe_url, timeout=timeout)
    validate_surah_payload(1, probe_payload)

    return {
        "version": FALLBACK_VERSION,
        "last_update": FALLBACK_LAST_UPDATE,
        "title": FALLBACK_TITLE,
    }


def _as_positive_int(value: Any, field: str, surah: int) -> int:
    if isinstance(value, bool):
        raise ValidationError(f"Invalid {field} in Surah {surah}: {value!r}")
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"Invalid {field} in Surah {surah}: {value!r}") from exc
    if str(number) != str(value) or number < 1:
        raise ValidationError(f"Invalid {field} in Surah {surah}: {value!r}")
    return number


def validate_surah_payload(surah_number: int, payload: Any) -> list[dict[str, Any]]:
    """Validate one API response and retain its translation/footnotes verbatim."""
    if not isinstance(payload, dict) or not isinstance(payload.get("result"), list):
        raise ValidationError(f"QuranEnc response for Surah {surah_number} has no result array.")
    expected_count = EXPECTED_AYAH_COUNTS[surah_number - 1]
    result = payload["result"]
    if len(result) != expected_count:
        raise ValidationError(
            f"Surah {surah_number}: expected {expected_count} ayahs, received {len(result)}."
        )
    rows = []
    seen: set[tuple[int, int]] = set()
    for index, item in enumerate(result, 1):
        if not isinstance(item, dict):
            raise ValidationError(f"Surah {surah_number}, result[{index - 1}] is not an object.")
        returned_surah = _as_positive_int(item.get("sura"), "sura", surah_number)
        ayah = _as_positive_int(item.get("aya"), "aya", surah_number)
        if returned_surah != surah_number:
            raise ValidationError(
                f"API returned Surah {returned_surah} while requesting Surah {surah_number}."
            )
        text = item.get("translation")
        footnotes = item.get("footnotes", "")
        if not isinstance(text, str) or not text.strip():
            raise ValidationError(f"Missing translation text at {surah_number}:{ayah}.")
        if footnotes is None:
            footnotes = ""
        if not isinstance(footnotes, str):
            raise ValidationError(f"Footnotes at {surah_number}:{ayah} must be text.")
        key = (surah_number, ayah)
        if key in seen:
            raise ValidationError(f"Duplicate QuranEnc reference {surah_number}:{ayah}.")
        seen.add(key)
        rows.append({
            "surah_number": surah_number,
            "ayah_number": ayah,
            "text": text,
            "footnotes": footnotes,
        })
    expected_ayahs = set(range(1, expected_count + 1))
    actual_ayahs = {row["ayah_number"] for row in rows}
    if actual_ayahs != expected_ayahs:
        missing = sorted(expected_ayahs - actual_ayahs)
        extra = sorted(actual_ayahs - expected_ayahs)
        raise ValidationError(
            f"Surah {surah_number} has incomplete numbering; missing={missing[:10]}, "
            f"unexpected={extra[:10]}."
        )
    return rows


def fetch_complete_dataset(timeout: float = 30.0) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Fetch all 114 Surahs and validate the exact 6,236-reference dataset."""
    metadata = fetch_metadata(timeout=timeout)
    verses: list[dict[str, Any]] = []
    for surah_number in range(1, 115):
        url = f"{API_BASE}/translation/sura/{TRANSLATION_KEY}/{surah_number}"
        verses.extend(validate_surah_payload(
            surah_number, _request_json(url, timeout=timeout)
        ))
    validate_complete_dataset(verses)
    return metadata, verses


def validate_complete_dataset(verses: list[dict[str, Any]]) -> None:
    """Require each canonical Surah:Ayah reference exactly once (6,236 total)."""
    expected = {
        (surah, ayah)
        for surah, count in enumerate(EXPECTED_AYAH_COUNTS, start=1)
        for ayah in range(1, count + 1)
    }
    actual = [(row["surah_number"], row["ayah_number"]) for row in verses]
    actual_set = set(actual)
    if len(actual) != 6236 or len(actual_set) != 6236 or actual_set != expected:
        missing = sorted(expected - actual_set)
        extra = sorted(actual_set - expected)
        raise ValidationError(
            "Chichewa dataset is not a complete, unique 6,236-ayah edition: "
            f"received={len(actual)}, unique={len(actual_set)}, "
            f"missing={len(missing)} {missing[:10]}, unexpected={len(extra)} {extra[:10]}."
        )


def import_quranenc_translation(
    conn: sqlite3.Connection,
    metadata: dict[str, Any],
    verses: list[dict[str, Any]],
) -> int:
    """Validate against local Arabic references, then import atomically."""
    validate_complete_dataset(verses)
    expected = {(row["surah_number"], row["ayah_number"]) for row in verses}
    local = {
        (row["surah_number"], row["ayah_number"])
        for row in conn.execute("SELECT surah_number, ayah_number FROM verses")
    }
    missing = sorted(expected - local)
    if missing:
        raise ValidationError(
            f"Local Arabic database is missing {len(missing)} required references: "
            f"{missing[:10]}. Import and verify the complete Arabic dataset first."
        )
    if local != expected:
        # Extra local rows are not an error; only the required canonical refs matter.
        pass

    version = metadata["version"]
    last_update = metadata.get("last_update")
    source_detail = (
        f"{ATTRIBUTION} Edition version: {version}. "
        f"Last update: {last_update if last_update is not None else 'Not provided'}."
    )
    try:
        conn.execute("SAVEPOINT import_quranenc_chichewa")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS translation_footnotes (
                translation_id INTEGER PRIMARY KEY
                    REFERENCES translations(id) ON DELETE CASCADE,
                footnotes TEXT NOT NULL DEFAULT ''
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS translation_editions (
                language_code TEXT NOT NULL,
                translator TEXT NOT NULL,
                source_name TEXT NOT NULL,
                translation_key TEXT NOT NULL,
                version TEXT NOT NULL,
                last_update TEXT,
                title TEXT NOT NULL,
                PRIMARY KEY (language_code, translator, source_name)
            )
            """
        )
        existing = conn.execute(
            """SELECT 1 FROM translations
               WHERE language_code=? AND translator=? AND source_name=? LIMIT 1""",
            (LANGUAGE_CODE, TRANSLATOR, SOURCE_NAME),
        ).fetchone()
        if existing:
            raise DatabaseError(
                "The QuranEnc Chichewa edition is already imported. "
                "No rows were changed; use a separate database for a clean re-import."
            )
        conn.executemany(
            """
            INSERT INTO translations
                (surah_number, ayah_number, language_code, translator, text,
                 source_name, source_url, license, attribution)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (row["surah_number"], row["ayah_number"], LANGUAGE_CODE,
                 TRANSLATOR, row["text"], SOURCE_NAME, SOURCE_URL,
                 "QuranEnc republication terms (not an SPDX license; see source page)", source_detail)
                for row in verses
            ],
        )
        inserted = conn.execute(
            """SELECT id, surah_number, ayah_number FROM translations
               WHERE language_code=? AND translator=? AND source_name=?""",
            (LANGUAGE_CODE, TRANSLATOR, SOURCE_NAME),
        ).fetchall()
        footnote_map = {
            (row["surah_number"], row["ayah_number"]): row["footnotes"]
            for row in verses
        }
        conn.executemany(
            "INSERT INTO translation_footnotes (translation_id, footnotes) VALUES (?, ?)",
            [
                (row["id"], footnote_map[(row["surah_number"], row["ayah_number"])])
                for row in inserted
            ],
        )
        conn.execute(
            """
            INSERT INTO translation_editions
                (language_code, translator, source_name, translation_key,
                 version, last_update, title)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (LANGUAGE_CODE, TRANSLATOR, SOURCE_NAME, TRANSLATION_KEY,
             version, None if last_update is None else str(last_update),
             metadata.get("title", "Chichewa Translation")),
        )
        conn.execute("RELEASE SAVEPOINT import_quranenc_chichewa")
    except Exception:
        conn.execute("ROLLBACK TO SAVEPOINT import_quranenc_chichewa")
        conn.execute("RELEASE SAVEPOINT import_quranenc_chichewa")
        raise
    return len(verses)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch and import the complete QuranEnc Chichewa translation."
    )
    parser.add_argument("--database", default="data/quran.db",
                        help="SQLite database path (default: data/quran.db)")
    parser.add_argument("--timeout", type=float, default=30.0,
                        help="HTTP timeout in seconds per request (default: 30)")
    args = parser.parse_args(argv)
    if args.timeout <= 0:
        parser.error("--timeout must be greater than zero")
    try:
        initialize_database(args.database)
        metadata, verses = fetch_complete_dataset(timeout=args.timeout)
        conn = connect(args.database)
        try:
            count = import_quranenc_translation(conn, metadata, verses)
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
            fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
            stored = conn.execute(
                """SELECT COUNT(*) FROM translations
                   WHERE language_code=? AND translator=? AND source_name=?""",
                (LANGUAGE_CODE, TRANSLATOR, SOURCE_NAME),
            ).fetchone()[0]
            footnotes = conn.execute(
                """SELECT COUNT(*) FROM translation_footnotes tf
                   JOIN translations t ON t.id=tf.translation_id
                   WHERE t.language_code=? AND t.translator=? AND t.source_name=?""",
                (LANGUAGE_CODE, TRANSLATOR, SOURCE_NAME),
            ).fetchone()[0]
            if integrity != "ok" or fk_errors or stored != 6236 or footnotes != 6236:
                raise DatabaseError(
                    f"Verification failed before commit: integrity={integrity}, "
                    f"foreign_key_errors={len(fk_errors)}, translations={stored}, "
                    f"footnotes={footnotes}."
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        if integrity != "ok" or fk_errors or stored != 6236 or footnotes != 6236:
            raise DatabaseError(
                f"Post-import verification failed: integrity={integrity}, "
                f"foreign_key_errors={len(fk_errors)}, translations={stored}, "
                f"footnotes={footnotes}."
            )
    except (ValidationError, DatabaseError, OSError, sqlite3.Error) as exc:
        print(f"QuranEnc import failed: {exc}", file=sys.stderr)
        return 1

    print(f"Imported and verified {count:,} Chichewa translation ayahs.")
    print(f"Translator: {TRANSLATOR}")
    print(f"Publisher: {SOURCE_NAME}")
    print(
        f"Edition: {metadata['version']} "
        f"(last update: {metadata.get('last_update') or 'not provided'})"
    )
    print("Reference validation: 6,236/6,236; all 114 Surahs.")
    print("SQLite integrity: ok; foreign-key errors: 0; footnote records: 6,236.")
    print(f"Database: {args.database}")
    print(f"Source: {SOURCE_URL}")
    print("Translation and footnote text were stored without trimming or rewriting.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
