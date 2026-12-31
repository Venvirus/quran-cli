#!/usr/bin/env python3
"""QuranEnc integration for quran-cli.

Downloads published translations without modifying their text and stores them
in a local SQLite database. The existing audio player is intentionally separate.
Only Python's standard library is required.
"""

import argparse
import json
import os
import sqlite3
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

API_BASE = "https://quranenc.com/api/v1"
DEFAULT_DB = os.path.expanduser("~/quran-cli/quran.sqlite3")
USER_AGENT = "quran-cli/0.1 (https://github.com/Venvirus/quran-cli)"
SURAH_NAMES = [
    "Al-Fatihah", "Al-Baqarah", "Ali 'Imran", "An-Nisa", "Al-Ma'idah",
    "Al-An'am", "Al-A'raf", "Al-Anfal", "At-Tawbah", "Yunus", "Hud",
    "Yusuf", "Ar-Ra'd", "Ibrahim", "Al-Hijr", "An-Nahl", "Al-Isra",
    "Al-Kahf", "Maryam", "Ta-Ha", "Al-Anbiya", "Al-Hajj", "Al-Mu'minun",
    "An-Nur", "Al-Furqan", "Ash-Shu'ara", "An-Naml", "Al-Qasas",
    "Al-Ankabut", "Ar-Rum", "Luqman", "As-Sajdah", "Al-Ahzab", "Saba",
    "Fatir", "Ya-Sin", "As-Saffat", "Sad", "Az-Zumar", "Ghafir",
    "Fussilat", "Ash-Shura", "Az-Zukhruf", "Ad-Dukhan", "Al-Jathiyah",
    "Al-Ahqaf", "Muhammad", "Al-Fath", "Al-Hujurat", "Qaf",
    "Adh-Dhariyat", "At-Tur", "An-Najm", "Al-Qamar", "Ar-Rahman",
    "Al-Waqi'ah", "Al-Hadid", "Al-Mujadilah", "Al-Hashr",
    "Al-Mumtahanah", "As-Saff", "Al-Jumu'ah", "Al-Munafiqun",
    "At-Taghabun", "At-Talaq", "At-Tahrim", "Al-Mulk", "Al-Qalam",
    "Al-Haqqah", "Al-Ma'arij", "Nuh", "Al-Jinn", "Al-Muzzammil",
    "Al-Muddaththir", "Al-Qiyamah", "Al-Insan", "Al-Mursalat",
    "An-Naba", "An-Nazi'at", "Abasa", "At-Takwir", "Al-Infitar",
    "Al-Mutaffifin", "Al-Inshiqaq", "Al-Buruj", "At-Tariq", "Al-A'la",
    "Al-Ghashiyah", "Al-Fajr", "Al-Balad", "Ash-Shams", "Al-Layl",
    "Ad-Duha", "Ash-Sharh", "At-Tin", "Al-Alaq", "Al-Qadr",
    "Al-Bayyinah", "Az-Zalzalah", "Al-Adiyat", "Al-Qari'ah",
    "At-Takathur", "Al-Asr", "Al-Humazah", "Al-Fil", "Quraysh",
    "Al-Ma'un", "Al-Kawthar", "Al-Kafirun", "An-Nasr", "Al-Masad",
    "Al-Ikhlas", "Al-Falaq", "An-Nas",
]


class QuranEncError(Exception):
    """Raised for API, validation, or local database errors."""


def api_get(path):
    request = Request(
        API_BASE + path,
        headers={"Accept": "application/json", "User-Agent": USER_AGENT},
    )
    try:
        with urlopen(request, timeout=30) as response:
            body = response.read().decode("utf-8")
    except HTTPError as exc:
        raise QuranEncError("QuranEnc returned HTTP {} for {}".format(exc.code, path))
    except (URLError, TimeoutError, OSError) as exc:
        raise QuranEncError("Could not reach QuranEnc: {}".format(exc))
    try:
        return json.loads(body)
    except json.JSONDecodeError as exc:
        raise QuranEncError("QuranEnc returned invalid JSON: {}".format(exc))


def connect_db(db_path=DEFAULT_DB):
    parent = os.path.dirname(os.path.abspath(db_path))
    os.makedirs(parent, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS translations (
            translation_key TEXT PRIMARY KEY,
            language_iso_code TEXT NOT NULL,
            title TEXT NOT NULL,
            version TEXT NOT NULL,
            last_update TEXT,
            synced_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS verses (
            translation_key TEXT NOT NULL,
            verse_id TEXT NOT NULL,
            sura INTEGER NOT NULL,
            aya INTEGER NOT NULL,
            arabic_text TEXT NOT NULL,
            translation TEXT NOT NULL,
            footnotes TEXT,
            PRIMARY KEY (translation_key, sura, aya),
            FOREIGN KEY (translation_key)
                REFERENCES translations(translation_key) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_verses_translation_text
            ON verses(translation_key, sura, aya);
        """
    )
    return connection


def fetch_translation_catalog(language="en"):
    language = quote(language, safe="")
    payload = api_get("/translations/list/{}/?localization=en".format(language))
    items = payload.get("translations") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        raise QuranEncError("Unexpected translation catalogue response")
    return items


def get_translation_metadata(translation_key):
    # The catalogue endpoint is the authoritative source for title and version.
    for item in fetch_translation_catalog():
        if item.get("key") == translation_key:
            version = item.get("version")
            title = item.get("title")
            if not version or not title:
                break
            return {
                "key": translation_key,
                "language_iso_code": item.get("language_iso_code") or "und",
                "title": title,
                "version": str(version),
                "last_update": str(item.get("last_update") or ""),
            }
    raise QuranEncError(
        "Translation {!r} was not found with a published version in QuranEnc's catalogue."
        .format(translation_key)
    )


def fetch_surah(translation_key, sura_number):
    if not 1 <= sura_number <= 114:
        raise QuranEncError("Surah number must be between 1 and 114")
    key = quote(translation_key, safe="")
    payload = api_get("/translation/sura/{}/{}".format(key, sura_number))
    rows = payload.get("result") if isinstance(payload, dict) else None
    if not isinstance(rows, list) or not rows:
        raise QuranEncError("No verses returned for {} / surah {}".format(
            translation_key, sura_number
        ))

    validated = []
    for row in rows:
        if not isinstance(row, dict):
            raise QuranEncError("Unexpected verse record from QuranEnc")
        required = ("id", "sura", "aya", "arabic_text", "translation")
        if any(field not in row or row[field] is None for field in required):
            raise QuranEncError("A verse is missing required published fields")
        # Preserve source strings exactly. Numeric fields are converted only for
        # database indexing; original IDs and text remain unchanged.
        validated.append((
            str(row["id"]), int(row["sura"]), int(row["aya"]),
            row["arabic_text"], row["translation"], row.get("footnotes"),
        ))
    return validated


def sync_translation(translation_key, surah=None, db_path=DEFAULT_DB):
    metadata = get_translation_metadata(translation_key)
    surahs = [surah] if surah is not None else range(1, 115)

    # Fetch and validate before writing, so an interrupted download cannot
    # leave a half-updated full translation in the local database.
    downloaded = {}
    for number in surahs:
        print("Downloading {}: surah {}/114...".format(translation_key, number))
        downloaded[number] = fetch_surah(translation_key, number)

    db = connect_db(db_path)
    try:
        with db:
            existing = db.execute(
                "SELECT version FROM translations WHERE translation_key = ?",
                (translation_key,),
            ).fetchone()
            # Never mix verses from different published translation versions.
            if existing and existing[0] != metadata["version"]:
                db.execute("DELETE FROM verses WHERE translation_key = ?", (translation_key,))
            db.execute(
                """INSERT INTO translations
                   (translation_key, language_iso_code, title, version, last_update, synced_at)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(translation_key) DO UPDATE SET
                     language_iso_code=excluded.language_iso_code,
                     title=excluded.title, version=excluded.version,
                     last_update=excluded.last_update, synced_at=excluded.synced_at""",
                (metadata["key"], metadata["language_iso_code"], metadata["title"],
                 metadata["version"], metadata["last_update"], int(time.time())),
            )
            if surah is None:
                db.execute("DELETE FROM verses WHERE translation_key = ?", (translation_key,))
            for number, rows in downloaded.items():
                db.execute(
                    "DELETE FROM verses WHERE translation_key = ? AND sura = ?",
                    (translation_key, number),
                )
                db.executemany(
                    """INSERT INTO verses
                       (translation_key, verse_id, sura, aya, arabic_text, translation, footnotes)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    [(translation_key,) + row for row in rows],
                )
    finally:
        db.close()
    return sum(len(rows) for rows in downloaded.values()), metadata


def list_local_translations(db_path=DEFAULT_DB):
    db = connect_db(db_path)
    try:
        return db.execute(
            """SELECT t.translation_key, t.title, t.version, t.language_iso_code,
                      COUNT(v.aya)
               FROM translations t LEFT JOIN verses v
                 ON v.translation_key = t.translation_key
               GROUP BY t.translation_key ORDER BY t.title"""
        ).fetchall()
    finally:
        db.close()


def read_surah(translation_key, sura_number, db_path=DEFAULT_DB):
    db = connect_db(db_path)
    try:
        metadata = db.execute(
            "SELECT title, version FROM translations WHERE translation_key = ?",
            (translation_key,),
        ).fetchone()
        if not metadata:
            raise QuranEncError(
                "Translation is not installed. Run: python quranenc.py sync {} --surah {}"
                .format(translation_key, sura_number)
            )
        rows = db.execute(
            """SELECT aya, arabic_text, translation, footnotes FROM verses
               WHERE translation_key = ? AND sura = ? ORDER BY aya""",
            (translation_key, sura_number),
        ).fetchall()
        if not rows:
            raise QuranEncError("Surah is not downloaded. Run: python quranenc.py sync {} --surah {}"
                                .format(translation_key, sura_number))
        return metadata, rows
    finally:
        db.close()


def command_list(args):
    for item in fetch_translation_catalog(args.language):
        print("{}\t{}\t{}\t{}".format(
            item.get("key", ""), item.get("language_iso_code", ""),
            item.get("version", ""), item.get("title", ""),
        ))


def command_sync(args):
    count, metadata = sync_translation(args.translation_key, args.surah, args.db)
    print("\nSaved {} verses.".format(count))
    print("Source: QuranEnc.com, {}, {}".format(metadata["title"], metadata["version"]))
    print("Database: {}".format(args.db))


def command_installed(args):
    rows = list_local_translations(args.db)
    if not rows:
        print("No QuranEnc translations installed yet.")
        return
    for key, title, version, language, count in rows:
        print("{} | {} | {} | {} verses".format(key, title, version, count))


def command_read(args):
    metadata, rows = read_surah(args.translation_key, args.surah, args.db)
    title, version = metadata
    surah_name = SURAH_NAMES[args.surah - 1]
    print("{} ({})".format(surah_name, args.surah))
    print("Translation: {}".format(title))
    print("=" * 72)
    for aya, arabic, translation, footnotes in rows:
        print("\n[{}:{}]".format(args.surah, aya))
        print(arabic)
        print(translation)
        print("Source: QuranEnc.com, {}, {}".format(title, version))
        if footnotes:
            print("\nFootnotes:")
            print(footnotes)


def build_parser():
    parser = argparse.ArgumentParser(
        description="Download and read QuranEnc translations offline."
    )
    parser.add_argument("--db", default=DEFAULT_DB, help="SQLite database path")
    commands = parser.add_subparsers(dest="command", required=True)

    catalog = commands.add_parser("list", help="List translations available from QuranEnc")
    catalog.add_argument("--language", default="en", help="ISO language code (default: en)")
    catalog.set_defaults(func=command_list)

    sync = commands.add_parser("sync", help="Download a translation or one surah")
    sync.add_argument("translation_key", help="QuranEnc key, e.g. english_rwwad")
    scope = sync.add_mutually_exclusive_group(required=True)
    scope.add_argument("--surah", type=int, help="Download one surah (1-114)")
    scope.add_argument("--all", action="store_true", help="Download all 114 surahs")
    sync.set_defaults(func=command_sync)

    installed = commands.add_parser("installed", help="Show locally installed translations")
    installed.set_defaults(func=command_installed)

    read = commands.add_parser("read", help="Read a locally downloaded surah")
    read.add_argument("surah", type=int, help="Surah number (1-114)")
    read.add_argument("--translation", dest="translation_key", required=True)
    read.set_defaults(func=command_read)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "sync" and args.surah is not None and not 1 <= args.surah <= 114:
        parser.error("--surah must be between 1 and 114")
    if args.command == "read" and not 1 <= args.surah <= 114:
        parser.error("surah must be between 1 and 114")
    try:
        args.func(args)
    except QuranEncError as exc:
        print("quran-cli: {}".format(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
