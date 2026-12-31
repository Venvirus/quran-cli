"""Interactive terminal interface for Quran CLI (stdlib curses)."""
from __future__ import annotations

import curses
import textwrap

from .database import open_database
from .quran_foundation import get_verse_transliteration
from .cli import (
    _format_latin_transliteration,
    _translation,
    default_database_path,
)


def _safe_add(stdscr, y: int, x: int, value: str, attr: int = 0) -> None:
    height, width = stdscr.getmaxyx()
    if y < 0 or y >= height or x >= width:
        return
    try:
        stdscr.addnstr(y, max(0, x), value, max(0, width - max(0, x) - 1), attr)
    except curses.error:
        pass


def _center(stdscr, y: int, value: str, attr: int = 0) -> None:
    width = stdscr.getmaxyx()[1]
    _safe_add(stdscr, y, max(0, (width - len(value)) // 2), value, attr)


def _init_colors() -> None:
    if not curses.has_colors():
        return
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_CYAN, -1)
    curses.init_pair(2, curses.COLOR_BLUE, -1)
    curses.init_pair(3, curses.COLOR_YELLOW, -1)
    curses.init_pair(4, curses.COLOR_WHITE, -1)


def _header(stdscr, subtitle: str = "") -> int:
    height, width = stdscr.getmaxyx()
    stdscr.erase()
    _center(stdscr, 1, "QURAN CLI", curses.color_pair(3) | curses.A_BOLD)
    _center(stdscr, 2, "Read • Reflect • Learn", curses.A_DIM)
    _center(
        stdscr, 3,
        "Chichewa translation: QuranEnc.com  |  Transliteration: Quran Foundation",
        curses.color_pair(1) | curses.A_DIM,
    )
    _center(
        stdscr, 4,
        "QuranEnc.com content used with permission from IslamHouse.com",
        curses.A_DIM,
    )
    _safe_add(stdscr, 5, 2, subtitle, curses.color_pair(1) | curses.A_BOLD)
    _safe_add(stdscr, height - 2, 2, "↑/↓ Navigate   ENTER Select   B Back   Q Quit", curses.A_DIM)
    return height


def _home(stdscr) -> str:
    options = [
        ("Browse Surahs", "browse"),
        ("Read an Ayah", "read"),
        ("Quit", "quit"),
    ]
    selected = 0
    while True:
        _header(stdscr, "HOME")
        for index, (label, _) in enumerate(options):
            attr = curses.A_REVERSE | curses.A_BOLD if index == selected else curses.A_NORMAL
            _safe_add(stdscr, 7 + index * 2, 5, f"  {label}", attr)
        stdscr.refresh()
        key = stdscr.getch()
        if key in (curses.KEY_UP, ord("k")):
            selected = (selected - 1) % len(options)
        elif key in (curses.KEY_DOWN, ord("j")):
            selected = (selected + 1) % len(options)
        elif key in (10, 13, curses.KEY_ENTER):
            return options[selected][1]
        elif key in (ord("q"), 27):
            return "quit"


def _browse(stdscr, database: str) -> int | None:
    with open_database(database) as conn:
        rows = conn.execute(
            "SELECT surah_number, name_english, ayah_count FROM surahs ORDER BY surah_number"
        ).fetchall()
    selected = 0
    offset = 0
    while True:
        height = _header(stdscr, "SELECT A SURAH")
        visible = max(1, height - 9)
        if selected < offset:
            offset = selected
        if selected >= offset + visible:
            offset = selected - visible + 1
        for row_index in range(offset, min(len(rows), offset + visible)):
            row = rows[row_index]
            name = row["name_english"] or f"Surah {row['surah_number']}"
            line = f"{row['surah_number']:>3}  {name:<28}  {row['ayah_count'] or '?'} Ayahs"
            attr = curses.A_REVERSE if row_index == selected else curses.A_NORMAL
            _safe_add(stdscr, 6 + row_index - offset, 3, line, attr)
        stdscr.refresh()
        key = stdscr.getch()
        if key in (curses.KEY_UP, ord("k")):
            selected = max(0, selected - 1)
        elif key in (curses.KEY_DOWN, ord("j")):
            selected = min(len(rows) - 1, selected + 1)
        elif key in (10, 13, curses.KEY_ENTER):
            return int(rows[selected]["surah_number"])
        elif key in (ord("b"), 27, ord("q")):
            return None


def _read_surah(stdscr, database: str, number: int) -> None:
    with open_database(database) as conn:
        info = conn.execute(
            "SELECT name_english, ayah_count FROM surahs WHERE surah_number=?", (number,)
        ).fetchone()
        if info is None:
            _message(stdscr, f"Surah {number} was not found in the local database.")
            return

        # Use canonical Surah metadata for navigation. Do not infer the Ayah
        # range from transliteration rows, which may be incomplete in a cache.
        total = info["ayah_count"]
        if not total:
            row = conn.execute(
                """SELECT MAX(CAST(substr(verse_key, instr(verse_key, ':') + 1) AS INTEGER))
                   FROM qf_transliteration_words
                   WHERE verse_key LIKE ? AND char_type_name='word'""",
                (f"{number}:%",),
            ).fetchone()
            total = row[0] or 0

        verses = []
        for ayah in range(1, total + 1):
            source = get_verse_transliteration(conn, number, ayah)
            translations = _translation(conn, number, ayah, "nya")
            verses.append((
                ayah,
                source,
                [entry["text"] for entry in translations],
            ))

    if not verses:
        _message(stdscr, f"No Ayah metadata is available for Surah {number}.")
        return

    # Build one continuous reading view. The viewport scrolls through the
    # complete Surah instead of requiring the user to advance Ayah by Ayah.
    lines = []
    width = max(20, stdscr.getmaxyx()[1] - 8)
    for ayah, source, translations in verses:
        lines.append((f"{number}:{ayah}", curses.color_pair(3) | curses.A_BOLD))
        if source:
            transliteration = _format_latin_transliteration(source, f"{number}:{ayah}")
            lines.extend((line, curses.color_pair(4)) for line in
                         (textwrap.wrap(transliteration, width=width) or [""]))
        else:
            lines.append(("[Transliteration not cached for this Ayah]", curses.A_DIM))
        if translations:
            for translation in translations:
                lines.extend((line, curses.color_pair(2)) for line in
                             (textwrap.wrap(translation, width=width) or [""]))
        else:
            lines.append(("[Chichewa translation not available]", curses.A_DIM))
        lines.append(("", curses.A_NORMAL))

    offset = 0
    while True:
        height = _header(
            stdscr,
            f"{info['name_english'] or f'Surah {number}'}  •  {total} Ayahs",
        )
        body_top = 6
        body_bottom = max(body_top + 1, height - 4)
        visible = body_bottom - body_top
        max_offset = max(0, len(lines) - visible)
        offset = min(offset, max_offset)

        for screen_row, (value, attr) in enumerate(lines[offset:offset + visible]):
            _safe_add(stdscr, body_top + screen_row, 4, value, attr)

        _safe_add(
            stdscr, height - 4, 3,
            f"Lines {offset + 1}-{min(offset + visible, len(lines))} of {len(lines)}",
            curses.A_DIM,
        )
        _safe_add(
            stdscr, height - 2, 2,
            "↑/↓ Scroll   PgUp/PgDn Page   B Back   Q Quit",
            curses.A_DIM,
        )
        stdscr.refresh()
        key = stdscr.getch()
        if key in (curses.KEY_DOWN, ord("j")):
            offset = min(max_offset, offset + 1)
        elif key in (curses.KEY_UP, ord("k")):
            offset = max(0, offset - 1)
        elif key == curses.KEY_NPAGE:
            offset = min(max_offset, offset + visible)
        elif key == curses.KEY_PPAGE:
            offset = max(0, offset - visible)
        elif key == curses.KEY_HOME:
            offset = 0
        elif key == curses.KEY_END:
            offset = max_offset
        elif key in (ord("b"), 27, ord("q")):
            return

def _read_reference(stdscr, database: str) -> None:
    curses.echo()
    _header(stdscr, "READ AN AYAH")
    _safe_add(stdscr, 7, 3, "Enter reference (Surah:Ayah): ")
    stdscr.refresh()
    try:
        raw = stdscr.getstr(7, 34, 16).decode("utf-8", "replace").strip()
    finally:
        curses.noecho()
    try:
        surah, ayah = (int(part) for part in raw.split(":"))
        if not 1 <= surah <= 114 or ayah < 1:
            raise ValueError
    except ValueError:
        _message(stdscr, "Invalid reference. Use a format such as 2:255.")
        return
    _read_single(stdscr, database, surah, ayah)


def _read_single(stdscr, database: str, surah: int, ayah: int) -> None:
    with open_database(database) as conn:
        source = get_verse_transliteration(conn, surah, ayah)
        translations = _translation(conn, surah, ayah, "nya")
    if not source:
        _message(stdscr, f"No cached transliteration for {surah}:{ayah}. Run quran-cli sync.")
        return
    height = _header(stdscr, "AYAH READER")
    _safe_add(stdscr, 6, 3, f"{surah}:{ayah}", curses.color_pair(3) | curses.A_BOLD)
    y = 8
    for value, attr in [
        (_format_latin_transliteration(source, f"{surah}:{ayah}"), curses.color_pair(4)),
        *[(item["text"], curses.color_pair(2)) for item in translations],
    ]:
        for line in textwrap.wrap(value, width=max(20, stdscr.getmaxyx()[1] - 8)) or [""]:
            _safe_add(stdscr, y, 4, line, attr)
            y += 1
        y += 1
    _safe_add(stdscr, height - 4, 3, "Press any key to return", curses.A_DIM)
    stdscr.refresh()
    stdscr.getch()


def _message(stdscr, message: str) -> None:
    _header(stdscr, "NOTICE")
    for index, line in enumerate(textwrap.wrap(message, width=max(20, stdscr.getmaxyx()[1] - 8))):
        _safe_add(stdscr, 7 + index, 4, line)
    _safe_add(stdscr, stdscr.getmaxyx()[0] - 4, 3, "Press any key to continue", curses.A_DIM)
    stdscr.refresh()
    stdscr.getch()


def _main(stdscr, database: str) -> None:
    curses.curs_set(0)
    _init_colors()
    while True:
        action = _home(stdscr)
        if action == "quit":
            return
        if action == "browse":
            number = _browse(stdscr, database)
            if number is not None:
                _read_surah(stdscr, database, number)
        elif action == "read":
            _read_reference(stdscr, database)


def run(database: str | None = None) -> int:
    """Launch the interactive terminal reader."""
    curses.wrapper(_main, database or default_database_path())
    return 0
