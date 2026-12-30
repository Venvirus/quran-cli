"""Import the official Tanzil 'Text (with aya numbers)' UTF-8 export.

Download the Uthmani edition from https://tanzil.net/download/, choose
"Text (with aya numbers)", and accept Tanzil's terms. The source file is
parsed without changing the verse text. Its copyright notice must be retained
in the database provenance and in any redistributed database/package.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from .database import DatabaseError, ValidationError, connect, initialize_database
from .import_arabic import import_arabic_dataset

TANZIL_DOWNLOAD_URL = "https://tanzil.net/download/"
TANZIL_LICENSE = (
    "Creative Commons Attribution 3.0 (CC BY 3.0), subject to Tanzil's terms: "
    "verbatim copying and distribution only; changing the Quran text is not "
    "allowed; identify Tanzil Project as the source, link to https://tanzil.net/, "
    "and include the complete Tanzil copyright notice."
)
TANZIL_ATTRIBUTION = """Tanzil Quran Text
Copyright (C) 2007-2021 Tanzil Project
License: Creative Commons Attribution 3.0

This copy of the Quran text is carefully produced, highly
verified and continuously monitored by a group of specialists
in Tanzil Project.

TERMS OF USE:

- Permission is granted to copy and distribute verbatim copies
  of this text, but CHANGING IT IS NOT ALLOWED.

- This Quran text can be used in any website or application,
  provided that its source (Tanzil Project) is clearly indicated,
  and a link is made to tanzil.net to enable users to keep
  track of changes.

- This copyright notice shall be included in all verbatim copies
  of the text, and shall be reproduced appropriately in all files
  derived from or containing substantial portion of the text.

Please check updates at: http://tanzil.net/updates/
"""


def load_tanzil_txt(path: str | Path) -> dict[str, Any]:
    """Parse Tanzil's pipe-delimited text export with explicit Surah/Ayah IDs.

    Expected data rows are: surah_number|ayah_number|verbatim_verse_text.
    Comment lines beginning with '#' (including the downloaded license block)
    and blank lines are ignored. Any other non-data line is rejected.
    """
    verses = []
    try:
        with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
            for line_number, raw_line in enumerate(stream, start=1):
                line = raw_line.rstrip("\r\n")
                if not line.strip() or line.lstrip().startswith("#"):
                    continue
                fields = line.split("|", 2)
                if len(fields) != 3:
                    raise ValidationError(
                        f"Invalid Tanzil row at line {line_number}; expected "
                        "surah|ayah|text (Text with aya numbers format)."
                    )
                surah_raw, ayah_raw, text = fields
                try:
                    surah = int(surah_raw)
                    ayah = int(ayah_raw)
                except ValueError as exc:
                    raise ValidationError(
                        f"Invalid Surah/Ayah number at Tanzil line {line_number}."
                    ) from exc
                if not text.strip():
                    raise ValidationError(
                        f"Empty verse text at Tanzil line {line_number}."
                    )
                verses.append({
                    "surah_number": surah,
                    "ayah_number": ayah,
                    "arabic_text": text,
                })
    except OSError as exc:
        raise ValidationError(f"Cannot read Tanzil text file: {exc}") from exc

    return {
        "format": "quran-cli.arabic",
        "format_version": 1,
        "metadata": {
            "dataset_key": "tanzil-uthmani-v1.1",
            "edition": "Tanzil Quran Text (Uthmani, Version 1.1)",
            "source_name": "Tanzil Project",
            "source_url": TANZIL_DOWNLOAD_URL,
            "license": TANZIL_LICENSE,
            "attribution": TANZIL_ATTRIBUTION,
            "text_type": "uthmani",
        },
        "verses": verses,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Import an unchanged Tanzil Uthmani text export into SQLite."
    )
    parser.add_argument("text_file", help="Tanzil 'Text (with aya numbers)' UTF-8 file")
    parser.add_argument(
        "--confirm-uthmani", action="store_true", required=True,
        help="Confirm that the downloaded Tanzil text type selected was Uthmani.",
    )
    parser.add_argument("--database", default="data/quran.db",
                        help="SQLite database path (default: data/quran.db)")
    args = parser.parse_args(argv)

    try:
        payload = load_tanzil_txt(args.text_file)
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
        print(f"Tanzil import failed: {exc}", file=sys.stderr)
        return 1

    print(f"Imported {count} Tanzil Uthmani verses across 114 Surahs.")
    print("Source: Tanzil Project — https://tanzil.net/")
    print(f"Database: {args.database}")
    print("Preserve the Tanzil copyright notice and do not modify the source text.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
