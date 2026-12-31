"""Import a source-attributed translation JSON dataset into SQLite.

The importer deliberately requires an existing Arabic verse for every
translation row. It never guesses Ayah numbering or creates missing content.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

from .database import DatabaseError, ValidationError, connect, initialize_database

REQUIRED_METADATA = ("language_code", "translator", "source_name")
OPTIONAL_METADATA = ("source_url", "license", "attribution")


def load_translation_file(path: str | Path) -> dict[str, Any]:
    """Load and validate the top-level JSON document."""
    try:
        with Path(path).open("r", encoding="utf-8") as stream:
            payload = json.load(stream)
    except (OSError, json.JSONDecodeError) as exc:
        raise ValidationError(f"Cannot read translation JSON: {exc}") from exc

    if not isinstance(payload, dict):
        raise ValidationError("The JSON root must be an object.")
    if payload.get("format") != "quran-cli.translation":
        raise ValidationError("Unsupported format; expected 'quran-cli.translation'.")
    if payload.get("format_version") != 1:
        raise ValidationError("Unsupported translation format_version; expected 1.")

    metadata = payload.get("metadata")
    verses = payload.get("verses")
    if not isinstance(metadata, dict):
        raise ValidationError("'metadata' must be a JSON object.")
    if not isinstance(verses, list) or not verses:
        raise ValidationError("'verses' must be a non-empty JSON array.")

    for field in REQUIRED_METADATA:
        value = metadata.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValidationError(f"metadata.{field} is required and cannot be blank.")
    for field in OPTIONAL_METADATA:
        value = metadata.get(field)
        if value is not None and not isinstance(value, str):
            raise ValidationError(f"metadata.{field} must be a string or null.")

    return payload


def import_translation(conn: sqlite3.Connection, payload: dict[str, Any]) -> int:
    """Validate the full dataset, then insert it atomically without overwrites."""
    metadata = payload["metadata"]
    language = metadata["language_code"].strip()
    translator = metadata["translator"].strip()
    source_name = metadata["source_name"].strip()

    if len(language) > 35 or any(ch.isspace() for ch in language):
        raise ValidationError("metadata.language_code must be a language tag such as 'nya'.")

    rows = []
    seen = set()
    for index, item in enumerate(payload["verses"], start=1):
        if not isinstance(item, dict):
            raise ValidationError(f"verses[{index - 1}] must be an object.")
        surah = item.get("surah_number")
        ayah = item.get("ayah_number")
        text = item.get("text")
        if type(surah) is not int or not 1 <= surah <= 114:
            raise ValidationError(f"verses[{index - 1}].surah_number must be 1–114.")
        if type(ayah) is not int or ayah < 1:
            raise ValidationError(f"verses[{index - 1}].ayah_number must be a positive integer.")
        if not isinstance(text, str) or not text.strip():
            raise ValidationError(f"Translation text is empty at {surah}:{ayah}.")
        key = (surah, ayah)
        if key in seen:
            raise ValidationError(f"Duplicate translation verse in file: {surah}:{ayah}.")
        seen.add(key)
        rows.append((surah, ayah, language, translator, text.strip(), source_name,
                     metadata.get("source_url"), metadata.get("license"),
                     metadata.get("attribution")))

    # Validate all references before writing anything.
    missing = [
        f"{surah}:{ayah}"
        for surah, ayah in sorted(seen)
        if conn.execute(
            "SELECT 1 FROM verses WHERE surah_number=? AND ayah_number=?",
            (surah, ayah),
        ).fetchone() is None
    ]
    if missing:
        preview = ", ".join(missing[:10])
        suffix = " ..." if len(missing) > 10 else ""
        raise ValidationError(
            f"{len(missing)} translation reference(s) have no imported Arabic verse: "
            f"{preview}{suffix}. Import and verify Arabic text first."
        )

    try:
        conn.execute("SAVEPOINT import_translation")
        conn.executemany(
            """
            INSERT INTO translations
                (surah_number, ayah_number, language_code, translator, text,
                 source_name, source_url, license, attribution)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.execute("RELEASE SAVEPOINT import_translation")
    except sqlite3.IntegrityError as exc:
        conn.execute("ROLLBACK TO SAVEPOINT import_translation")
        conn.execute("RELEASE SAVEPOINT import_translation")
        if "UNIQUE" in str(exc):
            raise DatabaseError(
                "A translation row already exists for this source and reference; "
                "no rows were imported. Use a distinct source/translator identity "
                "or remove the existing dataset deliberately."
            ) from exc
        raise DatabaseError(f"Translation import failed: {exc}") from exc
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Import a validated quran-cli translation JSON file into SQLite."
    )
    parser.add_argument("json_file", help="Path to a quran-cli.translation JSON file")
    parser.add_argument("--database", default="data/quran.db",
                        help="SQLite database path (default: data/quran.db)")
    args = parser.parse_args(argv)

    try:
        payload = load_translation_file(args.json_file)
        initialize_database(args.database)
        conn = connect(args.database)
        try:
            count = import_translation(conn, payload)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    except (ValidationError, DatabaseError) as exc:
        print(f"Import failed: {exc}", file=sys.stderr)
        return 1

    meta = payload["metadata"]
    print(f"Imported {count} {meta['language_code']} translation verses.")
    print(f"Source: {meta['source_name']} — {meta['translator']}")
    print(f"Database: {args.database}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
