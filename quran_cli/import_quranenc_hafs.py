"""Import QuranEnc's matching Uthmanic Hafs v20 text and font assets."""
from __future__ import annotations

import csv
import io
import os
import sqlite3
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from .database import ValidationError
from .import_arabic import (
    EXPECTED_AYAH_COUNTS,
    EXPECTED_TOTAL_AYAHS,
)

ARCHIVE_URL = "https://quranenc.com/downloads/assets/Hafs_20.zip"
SOURCE_URL = "https://quranenc.com/en/home/api/"
DATASET_KEY = "quranenc-hafs-v20"
EDITION = "Uthmanic Hafs v2.0"
SOURCE_NAME = "QuranEnc.com"
ATTRIBUTION = (
    "Arabic Quran text: QuranEnc.com, Uthmanic Hafs v2.0. "
    "The text is reproduced exactly as published. Source: QuranEnc.com"
)
LICENSE = (
    "Permission to include Quran_text.csv in quran-cli offline installations "
    "and provide it to users, as confirmed by the IslamHouse.com team. "
    "Keep the text unchanged, retain its source attribution, and fetch the "
    "latest file before each release. This permission does not cover fonts."
)

EXPECTED_FILES = {"Quran_text.csv", "Hafs_20.ttf", "Hafs_20.woff2"}
MAX_ARCHIVE_SIZE = 10 * 1024 * 1024
MAX_CSV_SIZE = 5 * 1024 * 1024
MAX_FONT_SIZE = 2 * 1024 * 1024


def parse_archive(payload: bytes) -> tuple[dict[str, Any], dict[str, bytes]]:
    """Validate the official archive and return an import payload and fonts."""
    if not isinstance(payload, bytes) or not payload:
        raise ValidationError("QuranEnc Hafs v20 archive is empty.")
    if len(payload) > MAX_ARCHIVE_SIZE:
        raise ValidationError("QuranEnc Hafs v20 archive exceeds the size limit.")

    try:
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            entries = archive.infolist()
            names = [entry.filename for entry in entries]

            if len(names) != len(set(names)):
                raise ValidationError("Hafs v20 archive contains duplicate filenames.")
            if set(names) != EXPECTED_FILES:
                raise ValidationError(
                    "Unexpected Hafs v20 archive contents. Expected exactly: "
                    + ", ".join(sorted(EXPECTED_FILES))
                )
            if any(
                entry.is_dir()
                or Path(entry.filename).name != entry.filename
                or entry.file_size <= 0
                for entry in entries
            ):
                raise ValidationError("Hafs v20 archive contains an invalid entry.")

            sizes = {entry.filename: entry.file_size for entry in entries}
            if sizes["Quran_text.csv"] > MAX_CSV_SIZE:
                raise ValidationError("Hafs v20 CSV exceeds the size limit.")
            if any(sizes[name] > MAX_FONT_SIZE for name in ("Hafs_20.ttf", "Hafs_20.woff2")):
                raise ValidationError("Hafs v20 font exceeds the size limit.")

            files = {name: archive.read(name) for name in EXPECTED_FILES}
    except (zipfile.BadZipFile, OSError, RuntimeError) as exc:
        raise ValidationError(f"Cannot read QuranEnc Hafs v20 archive: {exc}") from exc

    ttf = files["Hafs_20.ttf"]
    woff2 = files["Hafs_20.woff2"]
    if not (ttf.startswith(b"\x00\x01\x00\x00") or ttf.startswith(b"OTTO")):
        raise ValidationError("Hafs_20.ttf has an invalid TrueType/OpenType signature.")
    if not woff2.startswith(b"wOF2"):
        raise ValidationError("Hafs_20.woff2 has an invalid WOFF2 signature.")

    try:
        text_stream = io.TextIOWrapper(
            io.BytesIO(files["Quran_text.csv"]),
            encoding="utf-8-sig",
            newline="",
        )
        reader = csv.DictReader(text_stream)
        if reader.fieldnames != ["id", "sura", "aya", "uthmani"]:
            raise ValidationError(
                "Unexpected QuranEnc CSV columns; expected id,sura,aya,uthmani."
            )

        verses = []
        for index, row in enumerate(reader, start=1):
            try:
                record_id = int(row["id"])
                surah = int(row["sura"])
                ayah = int(row["aya"])
            except (TypeError, ValueError, KeyError) as exc:
                raise ValidationError(
                    f"Invalid QuranEnc CSV coordinates on row {index + 1}."
                ) from exc

            if record_id != index:
                raise ValidationError(
                    f"QuranEnc CSV ID sequence breaks at row {index}: {record_id}."
                )
            if not 1 <= surah <= 114:
                raise ValidationError(f"Invalid Surah number on CSV row {index + 1}.")
            if not 1 <= ayah <= EXPECTED_AYAH_COUNTS[surah - 1]:
                raise ValidationError(
                    f"Invalid Ayah coordinate {surah}:{ayah} on CSV row {index + 1}."
                )

            verse_text = row["uthmani"]
            if not isinstance(verse_text, str) or not verse_text.strip():
                raise ValidationError(f"Empty Arabic text at {surah}:{ayah}.")
            if not any("\u0600" <= char <= "\u06ff" for char in verse_text):
                raise ValidationError(f"No Arabic-script text at {surah}:{ayah}.")

            verses.append({
                "surah_number": surah,
                "ayah_number": ayah,
                "arabic_text": verse_text,
            })

    except (UnicodeDecodeError, csv.Error) as exc:
        raise ValidationError(f"Cannot parse QuranEnc Hafs v20 CSV: {exc}") from exc

    if len(verses) != EXPECTED_TOTAL_AYAHS:
        raise ValidationError(
            f"QuranEnc CSV contains {len(verses)} verses; "
            f"expected {EXPECTED_TOTAL_AYAHS}."
        )

    expected_coordinates = (
        (surah, ayah)
        for surah, count in enumerate(EXPECTED_AYAH_COUNTS, start=1)
        for ayah in range(1, count + 1)
    )
    for index, (verse, expected) in enumerate(zip(verses, expected_coordinates), start=1):
        actual = (verse["surah_number"], verse["ayah_number"])
        if actual != expected:
            raise ValidationError(
                f"QuranEnc CSV coordinate mismatch at record {index}: "
                f"expected {expected[0]}:{expected[1]}, got {actual[0]}:{actual[1]}."
            )

    metadata = {
        "dataset_key": DATASET_KEY,
        "edition": EDITION,
        "source_name": SOURCE_NAME,
        "source_url": SOURCE_URL,
        "license": LICENSE,
        "attribution": ATTRIBUTION,
        "text_type": "uthmani",
    }
    return {
        "format": "quran-cli.arabic",
        "format_version": 1,
        "metadata": metadata,
        "verses": verses,
    }, {
        "Hafs_20.ttf": ttf,
        "Hafs_20.woff2": woff2,
    }


def install_font_assets(database: str | Path, fonts: dict[str, bytes]) -> Path:
    """Atomically install the matching fonts beside the local database."""
    font_dir = Path(database).expanduser().resolve().parent / "quran-cli-assets" / "fonts"
    font_dir.mkdir(parents=True, exist_ok=True)

    for filename in ("Hafs_20.ttf", "Hafs_20.woff2"):
        data = fonts.get(filename)
        if not isinstance(data, bytes) or not data:
            raise ValidationError(f"Missing font asset: {filename}")
        fd, temporary_name = tempfile.mkstemp(prefix=f".{filename}.", dir=font_dir)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_name, font_dir / filename)
        except Exception:
            try:
                os.unlink(temporary_name)
            except FileNotFoundError:
                pass
            raise

    return font_dir
