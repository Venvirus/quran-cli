"""Import the official HadeethEnc English SQLite dataset.

Preserves original Hadith text, Arabic text, grading, attribution,
source IDs, category hierarchy, and category relationships.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

from .database import (
    DatabaseError,
    ValidationError,
    connect,
    initialize_database,
)

DATASET_KEY = "hadeethenc-en"
LANGUAGE_CODE = "en"

SOURCE_NAME = "HadeethEnc"
SOURCE_URL = "https://hadeethenc.com/en/browse/download/en/sqlite"
ATTRIBUTION = "Content reproduced from HadeethEnc. https://hadeethenc.com/"

# Record the applicable source terms without claiming an SPDX licence.
LICENSE_DESCRIPTION = (
    "HadeethEnc developer terms: offline storage permitted; "
    "translations must remain freely accessible and unaltered, "
    "with source attribution."
)

REQUIRED_TABLES = {
    "hadeeths",
    "categories",
    "category_hadeeth",
}

REQUIRED_COLUMNS = {
    "hadeeths": {
        "id",
        "title",
        "hadeeth",
        "explanation",
        "hints",
        "hadeeth_ar",
        "grade",
        "attribution",
        "tarteeb",
        "ar_version",
    },
    "categories": {
        "id",
        "title",
        "num",
        "parent_id",
    },
    "category_hadeeth": {
        "category_id",
        "hadeeth_id",
    }
}

def open_source_database(path: str | Path) -> sqlite3.Connection:
    """Open the HadeethEnc database in read-only mode."""
    source_path = Path(path).expanduser().resolve()

    if not source_path.is_file():
        raise ValidationError(
            f"HadeethEnc database does not exist: {source_path}"
        )

    try:
        conn = sqlite3.connect(
            source_path.as_uri() + "?mode=ro",
            uri=True,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON")
        return conn
    except sqlite3.Error as exc:
        raise ValidationError(
            f"Cannot open HadeethEnc database: {exc}"
        ) from exc


def validate_source_schema(conn: sqlite3.Connection) -> None:
    """Verify that the source contains the expected HadeethEnc tables."""
    tables = {
        row["name"]
        for row in conn.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            """
        )
    }

    missing_tables = REQUIRED_TABLES - tables
    if missing_tables:
        raise ValidationError(
            "HadeethEnc database is missing tables: "
            + ", ".join(sorted(missing_tables))
        )

    for table, required_columns in REQUIRED_COLUMNS.items():
        actual_columns = {
            row["name"]
            for row in conn.execute(f'PRAGMA table_info("{table}")')
        }

        missing_columns = required_columns - actual_columns
        if missing_columns:
            raise ValidationError(
                f"HadeethEnc table '{table}' is missing columns: "
                + ", ".join(sorted(missing_columns))
            )

    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        raise ValidationError(
            f"HadeethEnc database integrity check failed: {integrity}"
        )
def validate_source_records(
    conn: sqlite3.Connection,
) -> tuple[list[sqlite3.Row], list[sqlite3.Row], list[sqlite3.Row]]:
    """Validate source records and all category relationships."""

    hadeeths = conn.execute(
        "SELECT * FROM hadeeths ORDER BY id"
    ).fetchall()

    categories = conn.execute(
        "SELECT * FROM categories ORDER BY id"
    ).fetchall()

    links = conn.execute(
        "SELECT category_id, hadeeth_id FROM category_hadeeth"
    ).fetchall()

    if not hadeeths:
        raise ValidationError("HadeethEnc contains no Hadith records.")

    if not categories:
        raise ValidationError("HadeethEnc contains no categories.")

    hadeeth_ids = set()
    for row in hadeeths:
        if type(row["id"]) is not int or row["id"] <= 0:
            raise ValidationError("Invalid HadeethEnc Hadith ID.")

        if row["id"] in hadeeth_ids:
            raise ValidationError(
                f"Duplicate HadeethEnc Hadith ID: {row['id']}"
            )
        hadeeth_ids.add(row["id"])

        for field in ("title", "hadeeth", "explanation",
                      "hadeeth_ar", "grade", "attribution"):
            value = row[field]
            if not isinstance(value, str) or not value.strip():
                raise ValidationError(
                    f"Hadith {row['id']} has invalid {field}."
                )

        if row["hints"] is not None and not isinstance(row["hints"], str):
            raise ValidationError(
                f"Hadith {row['id']} has invalid hints."
            )

        if type(row["tarteeb"]) is not int:
            raise ValidationError(
                f"Hadith {row['id']} has invalid tarteeb."
            )

        if type(row["ar_version"]) is not int:
            raise ValidationError(
                f"Hadith {row['id']} has invalid ar_version."
            )

    category_ids = set()
    for row in categories:
        if type(row["id"]) is not int or row["id"] <= 0:
            raise ValidationError("Invalid HadeethEnc category ID.")

        if row["id"] in category_ids:
            raise ValidationError(
                f"Duplicate HadeethEnc category ID: {row['id']}"
            )
        category_ids.add(row["id"])

        if not isinstance(row["title"], str) or not row["title"].strip():
            raise ValidationError(
                f"Category {row['id']} has an empty title."
            )

        if type(row["num"]) is not int or row["num"] < 0:
            raise ValidationError(
                f"Category {row['id']} has invalid num."
            )

        if type(row["parent_id"]) is not int or row["parent_id"] < 0:
            raise ValidationError(
                f"Category {row['id']} has invalid parent_id."
            )

        if row["parent_id"] != 0 and row["parent_id"] not in category_ids:
            # Parent may appear later in source ordering; checked again below.
            continue

    for row in categories:
        parent_id = row["parent_id"]
        if parent_id != 0 and parent_id not in category_ids:
            raise ValidationError(
                f"Category {row['id']} references missing parent {parent_id}."
            )

    # Reject circular category hierarchies.
    parent_by_id = {
        row["id"]: row["parent_id"]
        for row in categories
    }

    completed = set()

    for category_id in parent_by_id:
        current = category_id
        path = set()

        while current != 0 and current not in completed:
            if current in path:
                raise ValidationError(
                    f"Circular category hierarchy detected "
                    f"at category {current}."
                )

            path.add(current)
            current = parent_by_id[current]

        completed.update(path)

    seen_links = set()
    for row in links:
        category_id = row["category_id"]
        hadeeth_id = row["hadeeth_id"]
        key = (category_id, hadeeth_id)

        if category_id not in category_ids:
            raise ValidationError(
                f"Category relationship references missing category {category_id}."
            )

        if hadeeth_id not in hadeeth_ids:
            raise ValidationError(
                f"Category relationship references missing Hadith {hadeeth_id}."
            )

        if key in seen_links:
            raise ValidationError(
                f"Duplicate category relationship: {category_id}:{hadeeth_id}."
            )

        seen_links.add(key)

    return hadeeths, categories, links

def import_hadeethenc(
    target: sqlite3.Connection,
    source: sqlite3.Connection,
) -> tuple[int, int, int]:
    """Import Hadith records, categories and relationships atomically."""

    validate_source_schema(source)
    hadeeths, categories, links = validate_source_records(source)

    if target.execute(
        "SELECT 1 FROM content_sources WHERE dataset_key = ?",
        (DATASET_KEY,),
    ).fetchone():
        raise DatabaseError(
            "HadeethEnc English is already registered. "
            "Refusing duplicate import."
        )

    if target.execute(
        "SELECT 1 FROM hadith_collections WHERE collection_key = ?",
        (DATASET_KEY,),
    ).fetchone():
        raise DatabaseError(
            "A HadeethEnc collection already exists. "
            "Refusing to overwrite it."
        )

    target.execute("SAVEPOINT import_hadeethenc")

    try:
        target.execute(
            """
            INSERT INTO hadith_collections
                (collection_key, name, language_code, source_name,
                 source_url, license, attribution)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                DATASET_KEY,
                "HadeethEnc English",
                LANGUAGE_CODE,
                SOURCE_NAME,
                SOURCE_URL,
                LICENSE_DESCRIPTION,
                ATTRIBUTION,
            ),
        )

        collection_id = target.execute(
            "SELECT id FROM hadith_collections WHERE collection_key = ?",
            (DATASET_KEY,),
        ).fetchone()["id"]

        target.executemany(
            """
            INSERT INTO hadith_entries
                (collection_id, hadith_reference, language_code,
                 narrator, text, grading, source_url,
                 source_record_id, title, explanation, hints,
                 arabic_text, source_attribution, original_order,
                 ar_version)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    collection_id,
                    str(row["id"]),
                    LANGUAGE_CODE,
                    None,
                    row["hadeeth"],
                    row["grade"],
                    SOURCE_URL,
                    row["id"],
                    row["title"],
                    row["explanation"],
                    row["hints"],
                    row["hadeeth_ar"],
                    row["attribution"],
                    row["tarteeb"],
                    row["ar_version"],
                )
                for row in hadeeths
            ],
        )

        target.executemany(
            """
            INSERT INTO hadith_categories
                (collection_id, source_category_id, title,
                 num, parent_source_category_id)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    collection_id,
                    row["id"],
                    row["title"],
                    row["num"],
                    row["parent_id"],
                )
                for row in categories
            ],
        )

        category_map = {
            row["source_category_id"]: row["id"]
            for row in target.execute(
                """
                SELECT id, source_category_id
                FROM hadith_categories
                WHERE collection_id = ?
                """,
                (collection_id,),
            )
        }

        hadith_map = {
            row["source_record_id"]: row["id"]
            for row in target.execute(
                """
                SELECT id, source_record_id
                FROM hadith_entries
                WHERE collection_id = ?
                """,
                (collection_id,),
            )
        }

        target.executemany(
            """
            INSERT INTO hadith_category_entries
                (category_id, hadith_entry_id)
            VALUES (?, ?)
            """,
            [
                (
                    category_map[row["category_id"]],
                    hadith_map[row["hadeeth_id"]],
                )
                for row in links
            ],
        )

        target.execute(
            """
            INSERT INTO content_sources
                (dataset_key, edition, source_name, source_url,
                 license, attribution, text_type)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                DATASET_KEY,
                "English",
                SOURCE_NAME,
                SOURCE_URL,
                LICENSE_DESCRIPTION,
                ATTRIBUTION,
                "Hadith",
            ),
        )

        target.execute("RELEASE SAVEPOINT import_hadeethenc")

    except Exception:
        target.execute("ROLLBACK TO SAVEPOINT import_hadeethenc")
        target.execute("RELEASE SAVEPOINT import_hadeethenc")
        raise

    return len(hadeeths), len(categories), len(links)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Import the HadeethEnc English SQLite dataset."
    )
    parser.add_argument(
        "--source",
        required=True,
        help="Path to the extracted HadeethEnc SQLite database.",
    )
    parser.add_argument(
        "--target",
        default="data/quran.db",
        help="Target Quran CLI database (default: data/quran.db).",
    )

    args = parser.parse_args()

    source_conn = None
    target_conn = None

    try:
        source_conn = open_source_database(args.source)
        initialize_database(args.target)
        target_conn = connect(args.target)

        imported = import_hadeethenc(target_conn, source_conn)
        target_conn.commit()

        print("HadeethEnc import completed successfully.")
        print(f"Hadith records: {imported[0]}")
        print(f"Categories: {imported[1]}")
        print(f"Category relationships: {imported[2]}")
        print(f"Target database: {Path(args.target).resolve()}")

        return 0

    except (DatabaseError, ValidationError, sqlite3.Error) as exc:
        if target_conn is not None:
            target_conn.rollback()

        print(f"Import failed: {exc}", file=sys.stderr)
        return 1

    finally:
        if source_conn is not None:
            source_conn.close()

        if target_conn is not None:
            target_conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
