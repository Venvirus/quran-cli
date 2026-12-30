"""Command-line reader for the local Quran SQLite database.

The CLI displays only content that has been imported from a verified source.
"""
from __future__ import annotations

import argparse
import re
import sys

from .database import (
    DatabaseError,
    ValidationError,
    get_surah_verses,
    get_verse,
    initialize_database,
    open_database,
    search_verses,
)

REFERENCE_RE = re.compile(r"^(\d{1,3}):(\d{1,3})$")


def _translation(conn, surah: int, ayah: int, language: str):
    return conn.execute(
        """
        SELECT text, translator, source_name
        FROM translations
        WHERE surah_number=? AND ayah_number=? AND language_code=?
        ORDER BY source_name, translator
        """,
        (surah, ayah, language),
    ).fetchall()


def _print_verse(conn, row, language: str | None = None) -> None:
    surah, ayah = row["surah_number"], row["ayah_number"]
    print(f"{surah}:{ayah}")
    print(row["arabic_text"])
    if language:
        translations = _translation(conn, surah, ayah, language)
        if not translations:
            print(f"[No {language} translation imported for {surah}:{ayah}]")
        else:
            for item in translations:
                print(f"[{language} — {item['translator']} / {item['source_name']}]")
                print(item["text"])
    print()


def command_init(args) -> int:
    path = initialize_database(args.database)
    print(f"Database initialized: {path}")
    return 0


def command_surah_list(args) -> int:
    with open_database(args.database) as conn:
        rows = conn.execute(
            """
            SELECT s.surah_number, s.name_arabic, s.name_english,
                   s.ayah_count, COUNT(v.id) AS imported_ayahs
            FROM surahs s
            LEFT JOIN verses v ON v.surah_number=s.surah_number
            GROUP BY s.surah_number
            ORDER BY s.surah_number
            """
        ).fetchall()
    for row in rows:
        name = row["name_english"] or f"Surah {row['surah_number']}"
        count = row["ayah_count"] if row["ayah_count"] is not None else "?"
        print(
            f"{row['surah_number']:>3}. {name} "
            f"({row['imported_ayahs']}/{count} Ayahs imported)"
        )
    return 0


def command_read(args) -> int:
    match = REFERENCE_RE.fullmatch(args.reference)
    if not match:
        print("Invalid reference. Use SURAH:AYAH, for example 2:255.", file=sys.stderr)
        return 2
    surah, ayah = map(int, match.groups())
    if not 1 <= surah <= 114 or ayah < 1:
        print("Surah must be 1–114 and Ayah must be positive.", file=sys.stderr)
        return 2
    with open_database(args.database) as conn:
        row = get_verse(conn, surah, ayah)
        if row is None:
            print(f"Verse {surah}:{ayah} is not available in this database.")
            return 1
        _print_verse(conn, row, args.language)
    return 0


def command_surah_read(args) -> int:
    with open_database(args.database) as conn:
        rows = get_surah_verses(conn, args.number)
        if not rows:
            print(f"No imported verses are available for Surah {args.number}.")
            return 1
        for row in rows:
            _print_verse(conn, row, args.language)
    return 0


def command_search(args) -> int:
    with open_database(args.database) as conn:
        rows = search_verses(conn, args.query, args.limit)
        for row in rows:
            print(f"{row['surah_number']}:{row['ayah_number']}  {row['arabic_text']}")
    if not rows:
        print("No matching imported verses found.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="quran",
        description="Offline Quran reader for Linux and Termux.",
    )
    parser.add_argument(
        "--database", default="data/quran.db",
        help="SQLite database path (default: data/quran.db)",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    init_parser = commands.add_parser("init", help="initialize the local database")
    init_parser.set_defaults(handler=command_init)

    surah_parser = commands.add_parser("surah", help="list or read Surahs")
    surah_commands = surah_parser.add_subparsers(dest="surah_action", required=True)
    list_parser = surah_commands.add_parser("list", help="list all 114 Surahs")
    list_parser.set_defaults(handler=command_surah_list)
    read_surah_parser = surah_commands.add_parser("read", help="read imported verses")
    read_surah_parser.add_argument("number", type=int, choices=range(1, 115))
    read_surah_parser.add_argument("--language", help="translation language code, e.g. nya")
    read_surah_parser.set_defaults(handler=command_surah_read)

    read_parser = commands.add_parser("read", help="read one verse, e.g. 2:255")
    read_parser.add_argument("reference")
    read_parser.add_argument("--language", help="translation language code, e.g. nya")
    read_parser.set_defaults(handler=command_read)

    search_parser = commands.add_parser("search", help="search imported Arabic Quran text")
    search_parser.add_argument("query", help="FTS5 search expression")
    search_parser.add_argument("--limit", type=int, default=20)
    search_parser.set_defaults(handler=command_search)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command != "init":
            # A missing database is initialized with an empty, correctly versioned schema.
            initialize_database(args.database)
        return args.handler(args)
    except (DatabaseError, ValidationError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
