"""One-command first-run installation of locally stored Quran and Hadith data."""
from __future__ import annotations

import io
import os
import sqlite3
import sys
import tempfile
from contextlib import closing
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

from .database import DatabaseError, ValidationError, connect, initialize_database
from .import_arabic import import_arabic_dataset
from .import_quranenc_hafs import (
    ARCHIVE_URL as HAFS_ARCHIVE_URL,
    DATASET_KEY as HAFS_DATASET_KEY,
    parse_archive as parse_hafs_archive,
    install_font_assets,
)
from .import_quranenc_chichewa import (
    LANGUAGE_CODE, SOURCE_NAME, TRANSLATOR,
    fetch_complete_dataset, import_quranenc_translation,
)
from .import_hadeethenc import SOURCE_URL as HADEETH_DOWNLOAD_URL, import_hadeethenc, open_source_database

def _download(url: str, *, data: bytes | None = None, timeout: float = 45.0) -> bytes:
    request = urllib.request.Request(
        url,
        data=data,
        headers={
            "User-Agent": "quran-cli/0.1 (+https://github.com/Venvirus/quran-cli)",
            "Accept": "*/*",
            "Content-Type": "application/x-www-form-urlencoded" if data else "application/octet-stream",
        },
        method="POST" if data else "GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise DatabaseError(f"Source returned HTTP {response.status}: {url}")
            payload = response.read()
    except (urllib.error.URLError, TimeoutError) as exc:
        raise DatabaseError(f"Download failed from {url}: {exc}") from exc
    if not payload:
        raise DatabaseError(f"Source returned an empty download: {url}")
    return payload


def _extract_sqlite(payload: bytes, destination: Path) -> Path:
    """Accept the provider's SQLite file directly or inside a ZIP archive."""
    if payload.startswith(b"SQLite format 3\x00"):
        destination.write_bytes(payload)
        return destination
    if zipfile.is_zipfile(io.BytesIO(payload)):
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            candidates = [
                item for item in archive.infolist()
                if not item.is_dir() and Path(item.filename).suffix.lower() in {".sqlite", ".sqlite3", ".db"}
            ]
            if len(candidates) != 1:
                raise ValidationError(
                    "HadeethEnc download archive must contain exactly one SQLite database; "
                    f"found {len(candidates)}."
                )
            destination.write_bytes(archive.read(candidates[0]))
            return destination
    raise ValidationError(
        "HadeethEnc did not return a SQLite database or ZIP archive. "
        "The provider download endpoint may have changed; no Hadith data was imported."
    )


def _count(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> int:
    return int(conn.execute(sql, params).fetchone()[0])


def _get_arabic_source(conn: sqlite3.Connection) -> dict | None:
    """Return Arabic provenance only when exactly one Uthmani source exists."""
    rows = conn.execute(
        """SELECT dataset_key, edition, source_name, source_url,
                  license, attribution
           FROM content_sources
           WHERE text_type='uthmani'
           LIMIT 2"""
    ).fetchall()

    if len(rows) != 1:
        return None

    return dict(rows[0])


def _confirm_content_terms(accept_terms: bool) -> None:
    """Require explicit confirmation before downloading third-party content."""
    if accept_terms:
        return

    if not sys.stdin.isatty():
        raise ValidationError(
            "Content terms have not been accepted. Review the QuranEnc, "
            "Tanzil, and HadeethEnc terms, then rerun with --accept-content-terms."
        )

    print("\nBefore downloading content, review the providers and their terms:")
    print("  QuranEnc Hafs v20: https://quranenc.com/en/home/api/")
    print("  QuranEnc: https://quranenc.com")
    print("  Tanzil Project (optional importer): https://tanzil.net/docs/text_license")
    print("  HadeethEnc: https://hadeethenc.com")
    print("The CLI preserves imported source text and stores provider attribution.")
    try:
        answer = input("Have you reviewed and accepted the applicable content terms? [y/N]: ")
    except EOFError as exc:
        raise ValidationError("Setup cancelled. No content was downloaded.") from exc
    if answer.strip().lower() not in {"y", "yes"}:
        raise ValidationError("Setup cancelled. No content was downloaded.")


def install(
    database: str | Path, timeout: float = 45.0, *, accept_terms: bool = False
) -> dict[str, int | str]:
    """Fetch, validate, and atomically install missing datasets into one DB."""
    database = Path(database).expanduser()
    print("[1/4] Preparing the local database...")
    initialize_database(database)

    with tempfile.TemporaryDirectory(prefix="quran-cli-setup-") as temp_dir:
        temp = Path(temp_dir)
        with closing(connect(database)) as conn:
            arabic_count = _count(conn, "SELECT COUNT(*) FROM verses")
            translation_count = _count(
                conn,
                "SELECT COUNT(*) FROM translations WHERE language_code=? AND translator=? AND source_name=?",
                (LANGUAGE_CODE, TRANSLATOR, SOURCE_NAME),
            )
            hadith_count = _count(
                conn,
                "SELECT COUNT(*) FROM hadith_entries he JOIN hadith_collections hc ON hc.id=he.collection_id WHERE hc.collection_key='hadeethenc-en'",
            )

            arabic_source = _get_arabic_source(conn) if arabic_count else None

            needs_download = (
                arabic_count == 0 or translation_count == 0 or hadith_count == 0
            )
            if needs_download:
                _confirm_content_terms(accept_terms)

            print("[2/4] Checking and downloading missing content...")
            arabic_payload = None
            arabic_fonts = None
            arabic_dataset_key = (
                arabic_source["dataset_key"] if arabic_source else None
            )

            if arabic_count == 0:
                print("Downloading QuranEnc Uthmanic Hafs v20 text and fonts...")
                archive = _download(HAFS_ARCHIVE_URL, timeout=timeout)
                arabic_payload, arabic_fonts = parse_hafs_archive(archive)
                arabic_dataset_key = HAFS_DATASET_KEY
            elif arabic_count != 6236:
                raise ValidationError(
                    f"Database contains {arabic_count} Arabic verses, not 6,236. "
                    "Setup will not overwrite or mix Quran editions."
                )
            elif arabic_dataset_key == HAFS_DATASET_KEY:
                font_dir = (
                    database.resolve().parent / "quran-cli-assets" / "fonts"
                )
                if not (
                    (font_dir / "Hafs_20.ttf").is_file()
                    and (font_dir / "Hafs_20.woff2").is_file()
                ):
                    print("Downloading missing QuranEnc Hafs v20 font assets...")
                    archive = _download(HAFS_ARCHIVE_URL, timeout=timeout)
                    _, arabic_fonts = parse_hafs_archive(archive)

            translation_data = None
            if translation_count == 0:
                print("Downloading the complete QuranEnc Chichewa translation...")
                translation_data = fetch_complete_dataset(timeout=timeout)
            elif translation_count != 6236:
                raise ValidationError(
                    f"Database contains {translation_count} Chichewa translation records; "
                    "expected 6,236. No existing content was changed."
                )

            hadith_source_path = None
            if hadith_count == 0:
                print("Downloading the HadeethEnc English SQLite dataset...")
                archive_bytes = _download(HADEETH_DOWNLOAD_URL, timeout=timeout)
                hadith_source_path = _extract_sqlite(
                    archive_bytes, temp / "hadeethenc-en.sqlite"
                )

            # All network downloads and source-format checks finish before writes.
            print("[3/4] Validating source data and importing content...")
            conn.execute("SAVEPOINT first_run_setup")
            try:
                if arabic_payload is not None:
                    count = import_arabic_dataset(conn, arabic_payload)
                    if count != 6236:
                        raise ValidationError(f"Arabic import count mismatch: {count}.")
                if translation_data is not None:
                    metadata, verses = translation_data
                    count = import_quranenc_translation(conn, metadata, verses)
                    if count != 6236:
                        raise ValidationError(f"Chichewa import count mismatch: {count}.")
                if hadith_source_path is not None:
                    source = open_source_database(hadith_source_path)
                    try:
                        imported = import_hadeethenc(conn, source)
                    finally:
                        source.close()
                else:
                    imported = (hadith_count, 0, 0)

                print("[4/4] Checking database integrity and imported record counts...")
                integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
                foreign_key_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
                final_arabic = _count(conn, "SELECT COUNT(*) FROM verses")
                final_translation = _count(
                    conn,
                    "SELECT COUNT(*) FROM translations WHERE language_code=? AND translator=? AND source_name=?",
                    (LANGUAGE_CODE, TRANSLATOR, SOURCE_NAME),
                )
                final_hadith = _count(
                    conn,
                    "SELECT COUNT(*) FROM hadith_entries he JOIN hadith_collections hc ON hc.id=he.collection_id WHERE hc.collection_key='hadeethenc-en'",
                )
                edition = conn.execute(
                    """SELECT version FROM translation_editions
                       WHERE language_code=? AND translator=? AND source_name=?""",
                    (LANGUAGE_CODE, TRANSLATOR, SOURCE_NAME),
                ).fetchone()
                if edition is None or not edition["version"].strip():
                    raise DatabaseError(
                        "QuranEnc Chichewa version metadata is missing. "
                        "The translation cannot be presented without its required version."
                    )
                chichewa_version = edition["version"].strip()

                arabic_source = None
                if arabic_dataset_key:
                    source_row = conn.execute(
                        """SELECT edition, source_name, attribution
                           FROM content_sources WHERE dataset_key=?""",
                        (arabic_dataset_key,),
                    ).fetchone()
                    if source_row is not None:
                        arabic_source = dict(source_row)

                if (
                    integrity != "ok" or foreign_key_errors
                    or final_arabic != 6236 or final_translation != 6236
                    or final_hadith < 1
                ):
                    raise DatabaseError(
                        "Post-install validation failed: "
                        f"integrity={integrity}, FK errors={len(foreign_key_errors)}, "
                        f"Arabic={final_arabic}, Chichewa={final_translation}, "
                        f"Hadith={final_hadith}."
                    )
                # All downloads, imports, and database checks have succeeded.
                # Install matching fonts immediately before committing.
                if arabic_fonts is not None:
                    install_font_assets(database, arabic_fonts)

                conn.execute("RELEASE SAVEPOINT first_run_setup")
                conn.commit()
            except Exception:
                conn.execute("ROLLBACK TO SAVEPOINT first_run_setup")
                conn.execute("RELEASE SAVEPOINT first_run_setup")
                conn.rollback()
                raise

    return {
        "arabic": 6236,
        "arabic_edition": (
            arabic_source["edition"] if arabic_source
            else "Existing edition (source metadata unavailable)"
        ),
        "arabic_source": (
            arabic_source["source_name"] if arabic_source
            else "Unknown source"
        ),
        "arabic_attribution": (
            arabic_source["attribution"] if arabic_source
            else "Arabic source attribution is unavailable in this legacy database."
        ),
        "chichewa": 6236,
        "chichewa_version": chichewa_version,
        "hadith": final_hadith,
        "database": str(database.resolve()),
    }


def main(argv: list[str] | None = None) -> int:
    import argparse
    import sys

    parser = argparse.ArgumentParser(
        description="Download and install the offline Quran and Hadith datasets."
    )
    from .cli import default_database_path

    parser.add_argument("--database", default=default_database_path())
    parser.add_argument("--timeout", type=float, default=45.0)
    parser.add_argument("--accept-content-terms", action="store_true", help="confirm acceptance of provider terms without prompting")
    args = parser.parse_args(argv)
    if args.timeout <= 0:
        parser.error("--timeout must be greater than zero")
    try:
        result = install(args.database, args.timeout, accept_terms=args.accept_content_terms)
    except (DatabaseError, ValidationError, OSError, sqlite3.Error) as exc:
        print(f"First-run setup failed: {exc}", file=sys.stderr)
        return 1

    print("\nQuran CLI content setup completed.")
    print(f"Arabic Quran verses: {result['arabic']:,}/6,236 ({result['arabic_edition']}; {result['arabic_source']})")
    print(f"Chichewa translation: {result['chichewa']:,}/6,236 (QuranEnc)")
    print(f"Chichewa Translation - Khalid Ibrahim Batyala, version {result['chichewa_version'].removeprefix('V').removeprefix('v')}. Source: QuranEnc.com")
    print(f"HadeethEnc English Hadith records: {result['hadith']:,}")
    print(f"Local database: {result['database']}")
    print("Your content is now stored locally for offline reading.")
    return 0
