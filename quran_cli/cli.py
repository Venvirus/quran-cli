"""Command-line reader for the local Quran SQLite database."""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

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


def default_database_path() -> str:
    """Use the user's data directory, while preserving an existing legacy DB."""
    configured = os.environ.get("QURAN_CLI_DATABASE")
    if configured:
        return str(Path(configured).expanduser())
    legacy = Path("data") / "quran.db"
    if legacy.is_file():
        return str(legacy)
    data_home = Path(
        os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))
    ).expanduser()
    return str(data_home / "quran-cli" / "quran.db")


def _supports_color() -> bool:
    return sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def _format_translation_text(text: str, language: str) -> str:
    if language == "nya" and _supports_color():
        return f"\033[32m{text}\033[0m"
    return text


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


def _translation_editions(conn, language: str):
    return conn.execute(
        """
        SELECT DISTINCT language_code, translator, source_name
        FROM translations
        WHERE language_code=?
        ORDER BY source_name, translator
        """,
        (language,),
    ).fetchall()


def _print_translation_header(editions) -> None:
    if not editions:
        return

    print("Translation editions:")
    for edition in editions:
        language = edition["language_code"]
        if language == "nya":
            label = "Chichewa (nya)"
        else:
            label = language
        print(
            f"  {label} — {edition['translator']} / "
            f"{edition['source_name']}"
        )
    print()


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
                print(_format_translation_text(item["text"], language))

    print()


def command_setup(args) -> int:
    from .setup import install

    result = install(args.database, timeout=args.timeout, accept_terms=args.accept_content_terms)
    print("\nQuran CLI content setup completed.")
    print(f"Arabic Quran verses: {result['arabic']:,}/6,236 (Tanzil Uthmani)")
    print(f"Chichewa translation: {result['chichewa']:,}/6,236 (QuranEnc)")
    print(f"HadeethEnc English Hadith records: {result['hadith']:,}")
    print(f"Local database: {result['database']}")
    print("Your content is now stored locally for offline reading.")
    return 0


def command_init(args) -> int:
    path = initialize_database(args.database)
    print(f"Database initialized: {path}")
    return 0


def command_surah_list(args) -> int:
    with open_database(args.database) as conn:
        rows = conn.execute(
            """
            SELECT
                s.surah_number,
                s.name_english,
                s.name_arabic,
                s.revelation_place,
                s.ayah_count,
                COUNT(v.id) AS imported_ayahs
            FROM surahs s
            LEFT JOIN verses v
                ON v.surah_number = s.surah_number
            GROUP BY
                s.surah_number,
                s.name_english,
                s.name_arabic,
                s.revelation_place,
                s.ayah_count
            ORDER BY s.surah_number
            """
        ).fetchall()

    print("\nQURAN — SURAHS")
    print("=" * 78)
    print(
        f"{'NO.':<5} {'SURAH NAME':<24} "
        f"{'ARABIC':<20} {'PLACE':<11} {'AYAH COUNT':>10}"
    )
    print("-" * 78)

    for row in rows:
        number = row["surah_number"]
        english = row["name_english"] or f"Surah {number}"
        arabic = row["name_arabic"] or "-"
        place = row["revelation_place"] or "-"
        expected = row["ayah_count"]
        imported = row["imported_ayahs"]

        count = str(expected) if expected is not None else "?"

        print(
            f"{number:>3}.  {english:<24.24} "
            f"{arabic:<20} {place:<11} "
            f"{imported:>4}/{count:<5}"
        )

    print("-" * 78)
    print(f"Total Surahs: {len(rows)}")
    return 0


def command_read(args) -> int:
    match = REFERENCE_RE.fullmatch(args.reference)
    if not match:
        print(
            "Invalid reference. Use SURAH:AYAH, for example 2:255.",
            file=sys.stderr,
        )
        return 2

    surah, ayah = map(int, match.groups())
    if not 1 <= surah <= 114 or ayah < 1:
        print(
            "Surah must be 1–114 and Ayah must be positive.",
            file=sys.stderr,
        )
        return 2

    with open_database(args.database) as conn:
        surah_info = conn.execute(
            "SELECT name_english, name_arabic FROM surahs WHERE surah_number = ?",
            (surah,),
        ).fetchone()

        row = get_verse(conn, surah, ayah)
        if row is None:
            print(f"Verse {surah}:{ayah} is not available in this database.")
            return 1

        if surah_info:
            name = surah_info["name_english"] or f"Surah {surah}"
            arabic_name = surah_info["name_arabic"]
            print(f"{name} ({arabic_name})" if arabic_name else name)
            print()

        if args.language:
            _print_translation_header(
                _translation_editions(conn, args.language)
            )
        _print_verse(conn, row, args.language)

    return 0


def command_surah_read(args) -> int:
    with open_database(args.database) as conn:
        surah = conn.execute(
            """
            SELECT name_english, name_arabic,
                   revelation_place, ayah_count
            FROM surahs
            WHERE surah_number = ?
            """,
            (args.number,),
        ).fetchone()

        if surah is None:
            print(f"Invalid Surah number: {args.number}")
            return 2

        rows = get_surah_verses(conn, args.number)
        if not rows:
            print(f"No imported verses are available for Surah {args.number}.")
            return 1

        name = surah["name_english"] or f"Surah {args.number}"
        arabic = surah["name_arabic"] or ""
        place = surah["revelation_place"] or "Unknown"
        total = surah["ayah_count"] or len(rows)

        print()
        print(f"{name} ({arabic})" if arabic else name)
        print(f"{place} • {total} Ayahs")
        print("=" * 48)
        print()

        if args.language:
            _print_translation_header(
                _translation_editions(conn, args.language)
            )

        for row in rows:
            _print_verse(conn, row, args.language)

    return 0


def command_search(args) -> int:
    with open_database(args.database) as conn:
        rows = search_verses(conn, args.query, args.limit)
        for row in rows:
            print(
                f"{row['surah_number']}:{row['ayah_number']}  "
                f"{row['arabic_text']}"
            )

    if not rows:
        print("No matching imported verses found.")
    return 0


def command_translation_list(args) -> int:
    with open_database(args.database) as conn:
        rows = conn.execute(
            """
            SELECT language_code, translator, source_name,
                   COUNT(*) AS verse_count
            FROM translations
            GROUP BY language_code, translator, source_name
            ORDER BY language_code, translator, source_name
            """
        ).fetchall()

    if not rows:
        print("No translations have been imported.")
        return 0

    print("LANGUAGE  VERSES  TRANSLATOR / SOURCE")
    for row in rows:
        print(
            f"{row['language_code']:<8}  {row['verse_count']:>6}  "
            f"{row['translator']} / {row['source_name']}"
        )
    return 0


def command_hadith_list(args) -> int:
    with open_database(args.database) as conn:
        rows = conn.execute(
            """
            SELECT
                hc.name,
                hc.language_code,
                hc.source_name,
                COUNT(he.id) AS hadith_count
            FROM hadith_collections AS hc
            LEFT JOIN hadith_entries AS he
                ON he.collection_id = hc.id
            GROUP BY
                hc.id,
                hc.name,
                hc.language_code,
                hc.source_name
            ORDER BY hc.language_code, hc.name
            """
        ).fetchall()

    if not rows:
        print("No Hadith collections have been imported.")
        return 0

    print("COLLECTION                 LANGUAGE  HADITHS  SOURCE")
    for row in rows:
        print(
            f"{row['name']:<26} "
            f"{row['language_code']:<9} "
            f"{row['hadith_count']:>7}  "
            f"{row['source_name']}"
        )

    return 0


def command_hadith_read(args) -> int:
    with open_database(args.database) as conn:
        rows = conn.execute(
            """
            SELECT
                he.hadith_reference,
                he.language_code,
                he.narrator,
                he.text,
                he.grading,
                he.source_url,
                he.title,
                he.explanation,
                he.arabic_text,
                he.source_attribution,
                hc.name AS collection_name,
                hc.source_name
            FROM hadith_entries AS he
            JOIN hadith_collections AS hc
                ON hc.id = he.collection_id
            WHERE he.hadith_reference = ?
            ORDER BY hc.name, he.language_code
            """,
            (args.reference,),
        ).fetchall()

    if not rows:
        print(f"No Hadith found with reference: {args.reference}")
        return 0

    if len(rows) > 1:
        print(f"Multiple Hadith records found for reference {args.reference}.")
        print("Specify a language or collection to narrow the result.")
        for row in rows:
            print(f"  {row['collection_name']} ({row['language_code']})")
        return 0

    row = rows[0]

    print(f"Hadith Reference: {row['hadith_reference']}")
    print(f"Collection: {row['collection_name']}")
    print(f"Language: {row['language_code']}")

    if row["title"]:
        print(f"Title: {row['title']}")

    if row["narrator"]:
        print(f"Narrator: {row['narrator']}")

    if row["arabic_text"]:
        print(f"\nArabic:\n{row['arabic_text']}")

    print(f"\nHadith:\n{row['text']}")

    if row["grading"]:
        print(f"\nGrading: {row['grading']}")

    if row["explanation"]:
        print(f"\nExplanation:\n{row['explanation']}")

    if row["source_attribution"]:
        print(f"\nAttribution: {row['source_attribution']}")

    if row["source_name"]:
        print(f"Source: {row['source_name']}")

    if row["source_url"]:
        print(f"Source URL: {row['source_url']}")

    return 0

    print("COLLECTION                 LANGUAGE  HADITHS  SOURCE")
    for row in rows:
        print(
            f"{row['name']:<26} "
            f"{row['language_code']:<9} "
            f"{row['hadith_count']:>7}  "
            f"{row['source_name']}"
        )

    return 0

def command_translation_search(args) -> int:
    if not args.query.strip():
        print("Translation search query cannot be empty.", file=sys.stderr)
        return 2

    if not 1 <= args.limit <= 500:
        print("Search limit must be between 1 and 500.", file=sys.stderr)
        return 2

    sql = """
        SELECT surah_number, ayah_number, language_code, translator,
               source_name, text
        FROM translations
        WHERE instr(text, ?) > 0
    """
    params = [args.query]

    if args.language:
        sql += " AND language_code=?"
        params.append(args.language)

    sql += " ORDER BY surah_number, ayah_number, language_code LIMIT ?"
    params.append(args.limit)

    with open_database(args.database) as conn:
        rows = conn.execute(sql, params).fetchall()

    if not rows:
        print("No matching imported translation text found.")
        return 0

    editions = sorted({
        (row["language_code"], row["translator"], row["source_name"])
        for row in rows
    })

    print("Translation editions:")
    for language, translator, source in editions:
        label = "Chichewa (nya)" if language == "nya" else language
        print(f"  {label} — {translator} / {source}")
    print()

    for row in rows:
        print(
            f"{row['surah_number']}:{row['ayah_number']}"
        )
        print(
            _format_translation_text(
                row["text"], row["language_code"]
            )
        )
        print()

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="quran",
        description="Offline Quran reader for Linux and Termux.",
    )
    parser.add_argument(
        "--database",
        default=default_database_path(),
        help="SQLite database path (default: user data directory)",
    )

    commands = parser.add_subparsers(dest="command", required=True)

    setup_parser = commands.add_parser(
        "setup",
        help="download and install the offline Quran and Hadith datasets",
    )
    setup_parser.add_argument(
        "--timeout", type=float, default=45.0,
        help="HTTP timeout in seconds per request (default: 45)",
    )
    setup_parser.add_argument(
        "--accept-content-terms", action="store_true",
        help="confirm acceptance of provider terms without an interactive prompt",
    )
    setup_parser.set_defaults(handler=command_setup)

    init_parser = commands.add_parser(
        "init", help="initialize the local database"
    )
    init_parser.set_defaults(handler=command_init)

    ls_parser = commands.add_parser("ls", help="list all Surahs")
    ls_parser.set_defaults(handler=command_surah_list)

    short_surah_parser = commands.add_parser(
        "s", help="read a Surah"
    )
    short_surah_parser.add_argument(
        "number", type=int, choices=range(1, 115)
    )
    short_surah_parser.add_argument(
        "-l", "--language", help="translation language code, e.g. nya"
    )
    short_surah_parser.set_defaults(handler=command_surah_read)

    tl_parser = commands.add_parser(
        "tl", help="list imported translations"
    )
    tl_parser.set_defaults(handler=command_translation_list)

    ts_parser = commands.add_parser(
        "ts", help="search imported translations"
    )
    ts_parser.add_argument("query")
    ts_parser.add_argument("-l", "--language")
    ts_parser.add_argument("--limit", type=int, default=20)
    ts_parser.set_defaults(handler=command_translation_search)

    surah_parser = commands.add_parser(
        "surah", help="list or read Surahs"
    )
    surah_commands = surah_parser.add_subparsers(
        dest="surah_action", required=True
    )

    list_parser = surah_commands.add_parser(
        "list", aliases=["ls"], help="list all 114 Surahs"
    )
    list_parser.set_defaults(handler=command_surah_list)

    read_surah_parser = surah_commands.add_parser(
        "read", help="read imported verses"
    )
    read_surah_parser.add_argument(
        "number", type=int, choices=range(1, 115)
    )
    read_surah_parser.add_argument(
        "-l", "--language", help="translation language code, e.g. nya"
    )
    read_surah_parser.set_defaults(handler=command_surah_read)

    read_parser = commands.add_parser(
        "read", aliases=["r"], help="read one verse, e.g. 2:255"
    )
    read_parser.add_argument("reference")
    read_parser.add_argument(
        "-l", "--language", help="translation language code, e.g. nya"
    )
    read_parser.set_defaults(handler=command_read)

    search_parser = commands.add_parser(
        "search", aliases=["f"], help="search imported Arabic Quran text"
    )
    search_parser.add_argument("query", help="FTS5 search expression")
    search_parser.add_argument("--limit", type=int, default=20)
    search_parser.set_defaults(handler=command_search)

    translation_parser = commands.add_parser(
        "translation", aliases=["t"], help="list and search imported translations"
    )
    translation_commands = translation_parser.add_subparsers(
        dest="translation_action", required=True
    )

    translation_list_parser = translation_commands.add_parser(
        "list", aliases=["tl"], help="list imported translation editions"
    )
    translation_list_parser.set_defaults(handler=command_translation_list)

    translation_search_parser = translation_commands.add_parser(
        "search", aliases=["ts"], help="search imported translation text"
    )
    translation_search_parser.add_argument("query")
    translation_search_parser.add_argument(
        "-l", "--language", help="filter by language code"
    )
    translation_search_parser.add_argument("--limit", type=int, default=20)
    translation_search_parser.set_defaults(
        handler=command_translation_search
    )


    hadith_parser = commands.add_parser(
        "hadith", help="list and search imported Hadith"
    )
    hadith_commands = hadith_parser.add_subparsers(
        dest="hadith_action", required=True
    )

    hadith_list_parser = hadith_commands.add_parser(
        "list", help="list imported Hadith collections"
    )
    hadith_list_parser.set_defaults(handler=command_hadith_list)

    hadith_read_parser = hadith_commands.add_parser(
        "read", help="read a Hadith by reference"
    )
    hadith_read_parser.add_argument(
        "reference",
        help="Hadith reference to display",
    )
    hadith_read_parser.set_defaults(handler=command_hadith_read)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        argv = ["setup"]
    args = parser.parse_args(argv)

    try:
        if args.command not in {"init", "setup"}:
            initialize_database(args.database)
        return args.handler(args)
    except (DatabaseError, ValidationError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
