"""Import a complete, source-attributed Arabic Quran text dataset.

The importer accepts only the documented JSON interchange format and checks
all 114 Surahs against the standard 6,236-Ayah count before writing anything.
It does not download, scrape, correct, or generate Quran text.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .database import (
    DatabaseError,
    ValidationError,
    connect,
    import_verses,
    initialize_database,
)

EXPECTED_AYAH_COUNTS = [7,286,200,176,120,165,206,75,129,109,123,111,43,52,99,128,111,110,98,135,112,78,118,64,77,227,93,88,69,60,34,30,73,54,45,83,182,88,75,85,54,53,89,59,37,35,38,29,18,45,60,49,62,55,78,96,29,22,24,13,14,11,11,18,12,12,30,52,52,44,28,28,20,56,40,31,50,40,46,42,29,19,36,25,22,17,19,26,30,20,15,21,11,8,8,19,5,8,8,11,11,8,3,9,5,4,7,3,6,3,5,4,5,6]
EXPECTED_TOTAL_AYAHS = sum(EXPECTED_AYAH_COUNTS)
REQUIRED_METADATA = (
    "dataset_key", "edition", "source_name", "source_url",
    "license", "attribution", "text_type",
)


def load_arabic_file(path: str | Path) -> dict[str, Any]:
    """Read a UTF-8 quran-cli.arabic JSON file and validate its envelope."""
    try:
        with Path(path).open("r", encoding="utf-8") as stream:
            payload = json.load(stream)
    except (OSError, json.JSONDecodeError) as exc:
        raise ValidationError(f"Cannot read Arabic Quran JSON: {exc}") from exc

    if not isinstance(payload, dict):
        raise ValidationError("The JSON root must be an object.")
    if payload.get("format") != "quran-cli.arabic":
        raise ValidationError("Unsupported format; expected 'quran-cli.arabic'.")
    if payload.get("format_version") != 1:
        raise ValidationError("Unsupported Arabic dataset format_version; expected 1.")
    metadata = payload.get("metadata")
    verses = payload.get("verses")
    if not isinstance(metadata, dict):
        raise ValidationError("'metadata' must be a JSON object.")
    for field in REQUIRED_METADATA:
        value = metadata.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValidationError(f"metadata.{field} is required and cannot be blank.")
    if not isinstance(verses, list):
        raise ValidationError("'verses' must be a JSON array.")
    return payload


def validate_arabic_dataset(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Require exactly 6,236 unique, contiguous, non-empty Arabic verse records."""
    verses = payload.get("verses")
    if not isinstance(verses, list):
        raise ValidationError("'verses' must be a JSON array.")

    by_surah: dict[int, dict[int, str]] = {number: {} for number in range(1, 115)}
    for index, item in enumerate(verses):
        if not isinstance(item, dict):
            raise ValidationError(f"verses[{index}] must be an object.")
        surah = item.get("surah_number")
        ayah = item.get("ayah_number")
        text = item.get("arabic_text")
        if type(surah) is not int or not 1 <= surah <= 114:
            raise ValidationError(f"verses[{index}].surah_number must be 1–114.")
        if type(ayah) is not int or not 1 <= ayah <= EXPECTED_AYAH_COUNTS[surah - 1]:
            raise ValidationError(f"Invalid Ayah number {surah}:{ayah}.")
        if not isinstance(text, str) or not text.strip():
            raise ValidationError(f"Arabic text is empty at {surah}:{ayah}.")
        if not any("\u0600" <= char <= "\u06ff" for char in text):
            raise ValidationError(f"No Arabic-script character found at {surah}:{ayah}.")
        if ayah in by_surah[surah]:
            raise ValidationError(f"Duplicate verse reference: {surah}:{ayah}.")
        by_surah[surah][ayah] = text

    errors = []
    for surah, expected in enumerate(EXPECTED_AYAH_COUNTS, start=1):
        actual_numbers = set(by_surah[surah])
        expected_numbers = set(range(1, expected + 1))
        if actual_numbers != expected_numbers:
            missing = sorted(expected_numbers - actual_numbers)
            unexpected = sorted(actual_numbers - expected_numbers)
            errors.append(
                f"Surah {surah}: expected Ayahs 1–{expected}; "
                f"missing={missing[:8]}, unexpected={unexpected[:8]}"
            )
    if len(verses) != EXPECTED_TOTAL_AYAHS:
        errors.append(
            f"Expected {EXPECTED_TOTAL_AYAHS} total verses; received {len(verses)}."
        )
    if errors:
        raise ValidationError("Dataset is incomplete or inconsistent: " + "; ".join(errors[:8]))

    # Preserve source ordering and exact text; no normalization or rewriting here.
    return [
        {"surah_number": item["surah_number"],
         "ayah_number": item["ayah_number"],
         "arabic_text": item["arabic_text"]}
        for item in verses
    ]


def import_arabic_dataset(conn, payload: dict[str, Any]) -> int:
    """Validate the complete dataset, then import verses and provenance atomically."""
    metadata = payload.get("metadata")
    if not isinstance(metadata, dict):
        raise ValidationError("'metadata' must be a JSON object.")
    for field in REQUIRED_METADATA:
        value = metadata.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValidationError(f"metadata.{field} is required and cannot be blank.")

    verses = validate_arabic_dataset(payload)
    if conn.execute("SELECT 1 FROM verses LIMIT 1").fetchone():
        raise DatabaseError(
            "Arabic verses already exist in this database. Refusing to mix or overwrite datasets."
        )

    try:
        conn.execute("SAVEPOINT import_arabic_dataset")
        count = import_verses(conn, verses)
        conn.execute(
            """
            INSERT INTO content_sources
                (dataset_key, edition, source_name, source_url, license, attribution, text_type)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            tuple(metadata[field].strip() for field in REQUIRED_METADATA),
        )
        conn.executemany(
            "UPDATE surahs SET ayah_count=? WHERE surah_number=?",
            [(count, number) for number, count in enumerate(EXPECTED_AYAH_COUNTS, start=1)],
        )
        conn.execute("RELEASE SAVEPOINT import_arabic_dataset")
    except Exception:
        conn.execute("ROLLBACK TO SAVEPOINT import_arabic_dataset")
        conn.execute("RELEASE SAVEPOINT import_arabic_dataset")
        raise
    return count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Import a complete, validated Arabic Quran JSON dataset."
    )
    parser.add_argument("json_file", help="Path to a quran-cli.arabic JSON file")
    parser.add_argument("--database", default="data/quran.db",
                        help="SQLite database path (default: data/quran.db)")
    args = parser.parse_args(argv)

    try:
        payload = load_arabic_file(args.json_file)
        initialize_database(args.database)
        conn = connect(args.database)
        try:
            count = import_arabic_dataset(conn, payload)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    except (ValidationError, DatabaseError) as exc:
        print(f"Import failed: {exc}", file=sys.stderr)
        return 1

    metadata = payload["metadata"]
    print(f"Imported {count} Arabic Quran verses across 114 Surahs.")
    print(f"Edition: {metadata['edition']}")
    print(f"Source: {metadata['source_name']}")
    print(f"Database: {args.database}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
