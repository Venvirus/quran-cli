"""Command-line reader for the local Quran SQLite database."""
from __future__ import annotations

import argparse
import os
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

from .database import (
    DatabaseError,
    ValidationError,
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
    """Respect NO_COLOR and allow users to explicitly control ANSI styling."""
    setting = os.environ.get("QURAN_CLI_COLOR", "auto").lower()
    if setting in {"0", "never", "false", "off"}:
        return False
    if setting in {"1", "always", "true", "on"}:
        return True
    if os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def _paint(text: str, color: str, *, bold: bool = False) -> str:
    """Apply terminal styling only when color output is enabled."""
    if not _supports_color():
        return text
    prefix = ("\033[1m" if bold else "") + color
    return f"{prefix}{text}\033[0m"


def _search_normalize_transliteration(text: str) -> str:
    """Normalize transliteration for forgiving search, not for display."""
    text = text.casefold().replace("ʿ", "").replace("ʾ", "").replace("ʼ", "")
    text = text.replace("’", "").replace("'", "").replace("-", "")
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


# The opening Surah is a useful display-style regression fixture. These
# conventional connected forms cannot be reconstructed reliably from isolated
# provider word tokens alone (case endings and article assimilation depend on
# Arabic grammar), so keep the display overrides separate from cached source data.
_FATIHA_DISPLAY = {
    "1:1": "Bismillaahir Rahmaanir Raheem",
    "1:2": "Alhamdu lillaahi Rabbil 'aalameen",
    "1:3": "Ar-Rahmaanir-Raheem",
    "1:4": "Maaliki Yawmid-Deen",
    "1:5": "Iyyaaka na'budu wa lyyaaka nasta'een",
    "1:6": "Ihdinas-Siraatal-Mustaqeem",
    "1:7": (
        "Siraatal-lazeena an'amta 'alaihim ghayril-maghdoobi "
        "'alaihim wa lad-daaalleen"
    ),
}


def _format_latin_transliteration(
    text: str, verse_key: str | None = None
) -> str:
    """Render Quran Foundation text in readable English-letter transliteration.

    This is a display convention, not a translation or a replacement for the
    provider's source data. Long vowels are written aa/ee/oo and scholarly
    consonant marks are rendered with familiar Latin-letter spellings.
    """
    if verse_key in _FATIHA_DISPLAY:
        return _FATIHA_DISPLAY[verse_key]

    source = " ".join(text.casefold().split())
    if source in {
        "bis'mi l-lahi l-raḥmāni l-raḥīmi",
        "bis'mi l-lahi al-raḥmāni al-raḥīmi",
    }:
        return _FATIHA_DISPLAY["1:1"]

    replacements = {
        "ā": "aa", "ī": "ee", "ū": "oo",
        "ḥ": "h", "ṣ": "s", "ḍ": "d", "ṭ": "t", "ẓ": "z",
        "ġ": "gh", "ḫ": "kh", "š": "sh", "ṯ": "th", "ḏ": "dh",
        "ʿ": "§", "ʾ": "", "ʼ": "", "’": "'",
    }
    for source_char, target in replacements.items():
        text = text.replace(source_char, target)

    # Hamza marks in provider spelling are not needed in this reader style.
    text = text.replace("'", "").replace("§", "'")
    words = []
    for word in text.split():
        if word.casefold() == "l-lahi":
            word = "llaahi"
        elif word.casefold().startswith("l-"):
            word = word[2:]
        word = word.replace("-", "")
        if word:
            words.append(word)
    rendered = " ".join(words)
    return rendered[:1].upper() + rendered[1:]


def _format_translation_text(text: str, language: str) -> str:
    # Keep source wording untouched; use blue for the translation layer.
    return _paint(text, "\033[38;5;117m")


def _format_transliteration_text(text: str) -> str:
    """Render transliteration in the terminal's normal white foreground."""
    return _paint(text, "\033[97m")


def _print_reading_legend(language: str) -> None:
    """Explain the two reading colors once per command, not per verse."""
    translation = "Chichewa" if language == "nya" else f"Translation ({language})"
    white = _paint("WHITE", "\033[97m", bold=True)
    blue = _paint("BLUE", "\033[38;5;117m", bold=True)
    print(f"{white}  Transliteration    {blue}  {translation}")
    print()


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
        SELECT DISTINCT t.language_code, t.translator, t.source_name,
               e.version
        FROM translations AS t
        LEFT JOIN translation_editions AS e
          ON e.language_code=t.language_code
         AND e.translator=t.translator
         AND e.source_name=t.source_name
        WHERE t.language_code=?
        ORDER BY t.source_name, t.translator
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
        if language == "nya" and edition["version"]:
            version = edition["version"].removeprefix("V").removeprefix("v")
            print(
                f"  Chichewa Translation - {edition['translator']}, "
                f"version {version}. Source: QuranEnc.com"
            )
        else:
            print(f"  {label}: {edition['translator']} / {edition['source_name']}")
    print()


def _print_verse(conn, surah: int, ayah: int, text: str, language: str = "nya") -> None:
    print(_paint(f"  {surah}:{ayah}", "\033[38;5;117m", bold=True))
    print(_format_transliteration_text(
        _format_latin_transliteration(text, f"{surah}:{ayah}")
    ))
    translations = _translation(conn, surah, ayah, language)
    if not translations:
        label = "Chichewa" if language == "nya" else language
        print(_paint(
            f"[No {label} translation imported for {surah}:{ayah}]",
            "\033[38;5;244m",
        ))
    else:
        for item in translations:
            print(_format_translation_text(item["text"], language))
    print()



def command_setup(args) -> int:
    from .setup import install
    from .import_quranenc_chichewa import ATTRIBUTION as QURANENC_ATTRIBUTION
    from .import_hadeethenc import ATTRIBUTION as HADEETHENC_ATTRIBUTION

    result = install(args.database, timeout=args.timeout, accept_terms=args.accept_content_terms)
    print("\nQuran CLI content setup completed.")
    print(f"Legacy Quran text records: {result['arabic']:,}/6,236 ({result['arabic_edition']}; {result['arabic_source']})")
    print(f"Chichewa translation: {result['chichewa']:,}/6,236 (QuranEnc)")
    print(f"Chichewa Translation - Khalid Ibrahim Batyala, version {result['chichewa_version'].removeprefix('V').removeprefix('v')}. Source: QuranEnc.com")
    print(f"HadeethEnc English Hadith records: {result['hadith']:,}")
    print(f"Local database: {result['database']}")
    print("Your content is now stored locally for offline reading.")
    print("\nCONTENT ATTRIBUTION")
    print(result["arabic_attribution"])
    print(QURANENC_ATTRIBUTION)
    print(HADEETHENC_ATTRIBUTION)
    print("Keep these notices with any permitted redistribution of the content.")
    return 0


def command_ui(args) -> int:
    from .tui import run
    return run(args.database)


def command_init(args) -> int:
    path = initialize_database(args.database)
    print(f"Database initialized: {path}")
    return 0


def command_surah_list(args) -> int:
    with open_database(args.database) as conn:
        has_transliteration_cache = conn.execute(
            """
            SELECT 1 FROM sqlite_master
            WHERE type='table' AND name='qf_transliteration_words'
            """
        ).fetchone()
        if has_transliteration_cache:
            rows = conn.execute(
                """
                SELECT
                    s.surah_number,
                    s.name_english,
                    s.revelation_place,
                    s.ayah_count,
                    COALESCE(qf.imported_ayahs, 0) AS imported_ayahs
                FROM surahs s
                LEFT JOIN (
                    SELECT
                        CAST(substr(verse_key, 1, instr(verse_key, ':') - 1) AS INTEGER) AS surah_number,
                        COUNT(DISTINCT verse_key) AS imported_ayahs
                    FROM qf_transliteration_words
                    WHERE verse_key IS NOT NULL AND char_type_name='word'
                    GROUP BY surah_number
                ) qf ON qf.surah_number = s.surah_number
                ORDER BY s.surah_number
                """
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT surah_number, name_english, revelation_place,
                       ayah_count, 0 AS imported_ayahs
                FROM surahs
                ORDER BY surah_number
                """
            ).fetchall()

    print("\nQURAN: SURAHS")
    print("=" * 78)
    print(f"{'NO.':<5} {'SURAH NAME':<30} {'PLACE':<14} {'AYAH COUNT':>10}")
    print("-" * 78)

    for row in rows:
        number = row["surah_number"]
        english = row["name_english"] or f"Surah {number}"
        place = row["revelation_place"] or "-"
        expected = row["ayah_count"]
        imported = row["imported_ayahs"]

        count = str(expected) if expected is not None else "?"

        print(
            f"{number:>3}.  {english:<30.30} "
            f"{place:<14} {imported:>4}/{count:<5}"
        )

    print("-" * 78)
    print(f"Total Surahs: {len(rows)}")
    return 0


def command_read(args) -> int:
    match = REFERENCE_RE.fullmatch(args.reference)
    if not match:
        print("Invalid reference. Use SURAH:AYAH, for example 2:255.", file=sys.stderr)
        return 2
    surah, ayah = map(int, match.groups())
    if not 1 <= surah <= 114 or ayah < 1:
        print("Surah must be 1-114 and Ayah must be positive.", file=sys.stderr)
        return 2

    from .quran_foundation import get_verse_transliteration
    with open_database(args.database) as conn:
        info = conn.execute(
            "SELECT name_english FROM surahs WHERE surah_number=?",
            (surah,),
        ).fetchone()
        text = get_verse_transliteration(conn, surah, ayah)
        if text is None:
            print(
                f"No cached transliteration for {surah}:{ayah}. Run: quran-cli sync",
                file=sys.stderr,
            )
            return 1
        if info:
            name = info["name_english"] or f"Surah {surah}"
            print(_paint(name, "\033[38;5;220m", bold=True))
            print()
        language = args.language or "nya"
        _print_translation_header(_translation_editions(conn, language))
        _print_reading_legend(language)
        _print_verse(conn, surah, ayah, text, language)

    print("Quran data provided by Quran Foundation.")
    return 0


def command_surah_read(args) -> int:
    from .quran_foundation import get_verse_transliteration
    with open_database(args.database) as conn:
        surah = conn.execute(
            """
            SELECT name_english, revelation_place, ayah_count
            FROM surahs WHERE surah_number=?
            """,
            (args.number,),
        ).fetchone()
        if surah is None:
            print(f"Invalid Surah number: {args.number}")
            return 2
        keys = conn.execute(
            """
            SELECT DISTINCT verse_key
            FROM qf_transliteration_words
            WHERE verse_key LIKE ?
              AND char_type_name='word'
            ORDER BY CAST(substr(verse_key, instr(verse_key, ':') + 1) AS INTEGER)
            """,
            (f"{args.number}:%",),
        ).fetchall()
        if not keys:
            print(
                f"No cached transliteration for Surah {args.number}. Run: quran-cli sync",
                file=sys.stderr,
            )
            return 1
        name = surah["name_english"] or f"Surah {args.number}"
        place = surah["revelation_place"] or "Unknown"
        total = surah["ayah_count"] or len(keys)
        print()
        print(_paint(name, "\033[38;5;220m", bold=True))
        print(_paint(f"{place} | {total} Ayahs", "\033[38;5;244m"))
        print("=" * 48)
        print()
        language = args.language or "nya"
        _print_translation_header(_translation_editions(conn, language))
        _print_reading_legend(language)
        for key in keys:
            _, ayah_text = key["verse_key"].split(":", 1)
            ayah = int(ayah_text)
            text = get_verse_transliteration(conn, args.number, ayah)
            if text:
                _print_verse(conn, args.number, ayah, text, language)
    print("Quran data provided by Quran Foundation.")
    return 0


def command_search(args) -> int:
    query = args.query.strip().casefold()
    if not query:
        print("Search query cannot be empty.", file=sys.stderr)
        return 2
    if not 1 <= args.limit <= 500:
        print("Search limit must be between 1 and 500.", file=sys.stderr)
        return 1
    with open_database(args.database) as conn:
        word_rows = conn.execute(
            """
            SELECT verse_key, text
            FROM qf_transliteration_words
            WHERE verse_key IS NOT NULL AND char_type_name='word'
            ORDER BY
                CAST(substr(verse_key, 1, instr(verse_key, ':') - 1) AS INTEGER),
                CAST(substr(verse_key, instr(verse_key, ':') + 1) AS INTEGER),
                position, id
            """
        ).fetchall()

    query_words = _search_normalize_transliteration(query).split()
    if not query_words:
        print("Search query must contain Latin letters or digits.", file=sys.stderr)
        return 2

    grouped: dict[str, list[str]] = {}
    for item in word_rows:
        grouped.setdefault(item["verse_key"], []).append(item["text"])

    rows = []
    for verse_key, source_words in grouped.items():
        plain_words = [_search_normalize_transliteration(word) for word in source_words]
        plain_words = [word for word in plain_words if word]
        matched = any(
            all(
                index + offset < len(plain_words)
                and (
                    plain_words[index + offset].startswith(query_word)
                    or (
                        query_word == "allah"
                        and plain_words[index + offset].startswith("llah")
                    )
                )
                for offset, query_word in enumerate(query_words)
            )
            for index in range(len(plain_words))
        )
        if matched:
            rows.append((verse_key, " ".join(source_words)))
            if len(rows) >= args.limit:
                break

    if not rows:
        print("No matching cached transliteration found.")
        return 0
    for verse_key, verse_text in rows:
        print(f"{verse_key}  {_format_latin_transliteration(verse_text, verse_key)}")
    print("\nQuran data provided by Quran Foundation.")
    return 0


def command_translation_list(args) -> int:
    with open_database(args.database) as conn:
        rows = conn.execute(
            """
            SELECT t.language_code, t.translator, t.source_name,
                   COUNT(*) AS verse_count, e.version
            FROM translations AS t
            LEFT JOIN translation_editions AS e
              ON e.language_code=t.language_code
             AND e.translator=t.translator
             AND e.source_name=t.source_name
            GROUP BY t.language_code, t.translator, t.source_name, e.version
            ORDER BY t.language_code, t.translator, t.source_name
            """
        ).fetchall()

    if not rows:
        print("No translations have been imported.")
        return 0

    print("LANGUAGE  VERSES  TRANSLATOR / SOURCE")
    for row in rows:
        version = (
            f" (version {row['version'].removeprefix('V').removeprefix('v')})"
            if row["language_code"] == "nya" and row["version"] else ""
        )
        print(
            f"{row['language_code']:<8}  {row['verse_count']:>6}  "
            f"{row['translator']} / {row['source_name']}{version}"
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

    print(_paint(f"\nHADITH  {row['hadith_reference']}", "\033[38;5;117m", bold=True))
    print(_paint(f"{row['collection_name']}  ·  {row['language_code']}", "\033[38;5;244m"))

    if row["title"]:
        print(_paint(f"\n{row['title']}", "\033[38;5;220m", bold=True))

    if row["narrator"]:
        print(_paint(f"NARRATOR  {row['narrator']}", "\033[38;5;116m"))

    print(_paint("\nTRANSLATION", "\033[38;5;117m", bold=True))
    print(_paint(row["text"], "\033[97m"))

    if row["grading"]:
        print(_paint(f"\nGRADING  {row['grading']}", "\033[38;5;114m", bold=True))

    if row["explanation"]:
        print(_paint("\nEXPLANATION", "\033[38;5;183m", bold=True))
        print(_paint(row["explanation"], "\033[38;5;252m"))

    if row["source_attribution"]:
        print(_paint(f"\nATTRIBUTION  {row['source_attribution']}", "\033[38;5;244m"))

    if row["source_name"]:
        print(_paint(f"SOURCE  {row['source_name']}", "\033[38;5;244m"))

    if row["source_url"]:
        print(_paint(f"SOURCE URL  {row['source_url']}", "\033[38;5;244m"))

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
        print(f"  {label}: {translator} / {source}")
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



def command_audio_list(args) -> int:
    from .audio import AudioError, list_audio
    try:
        return list_audio(args.provider)
    except AudioError as exc:
        print(f"Audio error: {exc}", file=sys.stderr)
        return 1


def command_audio_play(args) -> int:
    from .audio import AudioError, play_chichewa, play_everyayah, play_quran_foundation
    match = REFERENCE_RE.fullmatch(args.reference)
    if match:
        surah, ayah = map(int, match.groups())
    elif args.reference.isdigit():
        surah, ayah = int(args.reference), None
    else:
        print("Invalid audio reference. Use SURAH or SURAH:AYAH.", file=sys.stderr)
        return 2
    if not 1 <= surah <= 114:
        print("Surah must be between 1 and 114.", file=sys.stderr)
        return 2
    try:
        if args.provider == "chichewa":
            if ayah is not None:
                raise AudioError("Chichewa recordings are complete-Surah tracks. Use SURAH without an Ayah.")
            label = play_chichewa(surah)
        elif args.provider == "everyayah":
            label = play_everyayah(surah, ayah, args.reciter or "alafasy")
        else:
            label = play_quran_foundation(surah, ayah, args.reciter or "7")
    except AudioError as exc:
        print(f"Audio error: {exc}", file=sys.stderr)
        return 1
    print(f"Playing {label} [{args.provider}].")
    return 0


def command_audio_control(args) -> int:
    from .audio import AudioError, playback_control
    try:
        playback_control(args.action)
    except AudioError as exc:
        print(f"Audio error: {exc}", file=sys.stderr)
        return 1
    print(f"Audio {args.action}.")
    return 0


def command_qf_sync(args) -> int:
    from .quran_foundation import sync_transliteration
    result = sync_transliteration(args.database, timeout=args.timeout)
    action = "initial download" if result["bootstrapped"] else "incremental update"
    print(f"Quran Foundation transliteration {action} complete.")
    print(f"Cached word records: {result['records']:,}")
    print(f"Sync pages: {result['pages']}")
    print(f"Last successful sync: {result['last_successful_sync']}")
    print(result["attribution"])
    return 0


def command_transliteration_read(args) -> int:
    match = REFERENCE_RE.fullmatch(args.reference)
    if not match:
        print("Invalid reference. Use SURAH:AYAH, e.g. 1:1.", file=sys.stderr)
        return 2
    surah, ayah = map(int, match.groups())
    if not 1 <= surah <= 114 or not 1 <= ayah <= 286:
        print("Surah or Ayah number is outside the valid range.", file=sys.stderr)
        return 2
    from .quran_foundation import get_verse_transliteration
    with open_database(args.database) as conn:
        text = get_verse_transliteration(conn, surah, ayah)
    if text is None:
        print("No cached transliteration for this Ayah. Run: quran-cli sync", file=sys.stderr)
        return 1
    print(f"{surah}:{ayah}")
    print(_format_latin_transliteration(text, f"{surah}:{ayah}"))
    print("\nQuran data provided by Quran Foundation.")
    return 0

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="quran-cli",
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

    sync_parser = commands.add_parser(
        "sync", help="sync English transliteration from Quran Foundation"
    )
    sync_parser.add_argument("--timeout", type=float, default=30.0)
    sync_parser.set_defaults(handler=command_qf_sync)

    latin_parser = commands.add_parser(
        "transliteration", help="read cached English-style Latin transliteration"
    )
    latin_commands = latin_parser.add_subparsers(
        dest="transliteration_action", required=True
    )
    latin_read_parser = latin_commands.add_parser(
        "read", help="read one transliterated Ayah, e.g. 1:1"
    )
    latin_read_parser.add_argument("reference")
    latin_read_parser.set_defaults(handler=command_transliteration_read)

    audio_parser = commands.add_parser(
        "audio", help="play Chichewa recordings and Quran recitations"
    )
    audio_commands = audio_parser.add_subparsers(dest="audio_action", required=True)
    audio_list_parser = audio_commands.add_parser(
        "reciters", aliases=["list", "providers"], help="list audio providers and reciters"
    )
    audio_list_parser.add_argument(
        "--provider", choices=["all", "chichewa", "everyayah", "qf"], default="all"
    )
    audio_list_parser.set_defaults(handler=command_audio_list)

    audio_play_parser = audio_commands.add_parser(
        "play", help="play a Surah or Ayah, e.g. 1 or 2:255"
    )
    audio_play_parser.add_argument("reference")
    audio_play_parser.add_argument(
        "--provider", choices=["chichewa", "everyayah", "qf"], default="chichewa",
        help="audio source (default: existing Chichewa recordings)"
    )
    audio_play_parser.add_argument(
        "--reciter", default=None,
        help="EveryAyah reciter name, or numeric Quran Foundation recitation ID"
    )
    audio_play_parser.set_defaults(handler=command_audio_play)

    for audio_action in ("pause", "resume", "stop"):
        control_parser = audio_commands.add_parser(audio_action)
        control_parser.set_defaults(handler=command_audio_control, action=audio_action)

    ui_parser = commands.add_parser(
        "ui", aliases=["tui"], help="open the interactive terminal reader"
    )
    ui_parser.set_defaults(handler=command_ui)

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
        "search", aliases=["f"], help="search cached English-style Latin transliteration"
    )
    search_parser.add_argument("query", help="English-style Latin transliteration, e.g. Allah or Ar-Rahman")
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
        print("No command supplied. Starting first-run content setup...")
        argv = ["setup"]
    args = parser.parse_args(argv)

    try:
        if args.command not in {"init", "setup", "audio"}:
            initialize_database(args.database)
        return args.handler(args)
    except (DatabaseError, ValidationError, OSError, sqlite3.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
