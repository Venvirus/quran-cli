"""Offline SQLite storage for Quran text and related Islamic content.

This module stores source text locally. It does not download, scrape, or invent
religious content; callers must provide datasets they are authorized to use.
"""
from __future__ import annotations

import sqlite3
import unicodedata
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable, Iterator, Mapping, Any

from .surah_metadata import SURAHS
from .transliteration import transliteration_to_arabic

SCHEMA_VERSION = 4
DEFAULT_DATABASE = Path("data") / "quran.db"


class DatabaseError(Exception):
    """Base exception for database operations."""


class ValidationError(DatabaseError, ValueError):
    """Raised when imported content does not satisfy the data contract."""


class DuplicateVerseError(DatabaseError):
    """Raised when an import attempts to overwrite an existing verse."""


def normalize_arabic_for_search(text: str) -> str:
    """Normalize Arabic spelling for search without changing canonical text.

    Remove vowel marks and tatweel, and map Alef Wasla to ordinary Alef.
    This function is used only for the separate search_text representation.
    """
    normalized = unicodedata.normalize("NFC", text)
    normalized = normalized.replace("\u0671", "\u0627")
    return "".join(
        char for char in normalized
        if char != "\u0640" and unicodedata.category(char) != "Mn"
    )


def connect(database: str | Path = DEFAULT_DATABASE) -> sqlite3.Connection:
    """Open a configured SQLite connection, creating its parent directory."""
    path = Path(database)
    if str(database) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(database))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


@contextmanager
def open_database(database: str | Path = DEFAULT_DATABASE) -> Iterator[sqlite3.Connection]:
    """Yield a connection and commit on success or roll back on failure."""
    conn = connect(database)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize_database(database: str | Path = DEFAULT_DATABASE) -> Path | str:
    """Create or upgrade the local database schema; safe to run repeatedly."""
    with open_database(database) as conn:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise DatabaseError(
                f"Database schema version {version} is newer than supported "
                f"version {SCHEMA_VERSION}."
            )
        if version < 1:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS surahs (
                    surah_number INTEGER PRIMARY KEY CHECK (surah_number BETWEEN 1 AND 114),
                    name_arabic TEXT,
                    name_english TEXT,
                    revelation_place TEXT,
                    ayah_count INTEGER CHECK (ayah_count IS NULL OR ayah_count > 0)
                );

                CREATE TABLE IF NOT EXISTS verses (
                    id INTEGER PRIMARY KEY,
                    surah_number INTEGER NOT NULL REFERENCES surahs(surah_number),
                    ayah_number INTEGER NOT NULL CHECK (ayah_number > 0),
                    arabic_text TEXT NOT NULL CHECK (length(trim(arabic_text)) > 0),
                    search_text TEXT NOT NULL DEFAULT '',
                    UNIQUE (surah_number, ayah_number)
                );

                CREATE TABLE IF NOT EXISTS translations (
                    id INTEGER PRIMARY KEY,
                    surah_number INTEGER NOT NULL,
                    ayah_number INTEGER NOT NULL,
                    language_code TEXT NOT NULL,
                    translator TEXT NOT NULL,
                    text TEXT NOT NULL CHECK (length(trim(text)) > 0),
                    source_name TEXT NOT NULL,
                    source_url TEXT,
                    license TEXT,
                    attribution TEXT,
                    FOREIGN KEY (surah_number, ayah_number)
                        REFERENCES verses(surah_number, ayah_number),
                    UNIQUE (surah_number, ayah_number, language_code, translator, source_name)
                );

                CREATE TABLE IF NOT EXISTS tafsir_entries (
                    id INTEGER PRIMARY KEY,
                    surah_number INTEGER NOT NULL,
                    ayah_number INTEGER NOT NULL,
                    language_code TEXT NOT NULL,
                    author TEXT NOT NULL,
                    text TEXT NOT NULL CHECK (length(trim(text)) > 0),
                    source_name TEXT NOT NULL,
                    source_url TEXT,
                    license TEXT,
                    attribution TEXT,
                    FOREIGN KEY (surah_number, ayah_number)
                        REFERENCES verses(surah_number, ayah_number)
                );

                CREATE TABLE IF NOT EXISTS hadith_collections (
                    id INTEGER PRIMARY KEY,
                    collection_key TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    language_code TEXT,
                    source_name TEXT NOT NULL,
                    source_url TEXT,
                    license TEXT,
                    attribution TEXT
                );

                CREATE TABLE IF NOT EXISTS hadith_entries (
                    id INTEGER PRIMARY KEY,
                    collection_id INTEGER NOT NULL REFERENCES hadith_collections(id),
                    hadith_reference TEXT NOT NULL,
                    language_code TEXT NOT NULL,
                    narrator TEXT,
                    text TEXT NOT NULL CHECK (length(trim(text)) > 0),
                    grading TEXT,
                    source_url TEXT,
                    UNIQUE (collection_id, hadith_reference, language_code)
                );

                CREATE INDEX IF NOT EXISTS idx_verses_surah_ayah
                    ON verses(surah_number, ayah_number);
                CREATE INDEX IF NOT EXISTS idx_translations_lookup
                    ON translations(surah_number, ayah_number, language_code);
                CREATE INDEX IF NOT EXISTS idx_tafsir_lookup
                    ON tafsir_entries(surah_number, ayah_number, language_code);
                CREATE INDEX IF NOT EXISTS idx_hadith_collection
                    ON hadith_entries(collection_id, hadith_reference);

                CREATE VIRTUAL TABLE IF NOT EXISTS verse_fts USING fts5(
                    search_text,
                    content='verses',
                    content_rowid='id'
                );

                CREATE TRIGGER IF NOT EXISTS verses_ai AFTER INSERT ON verses BEGIN
                    INSERT INTO verse_fts(rowid, search_text)
                    VALUES (new.id, new.search_text);
                END;
                CREATE TRIGGER IF NOT EXISTS verses_ad AFTER DELETE ON verses BEGIN
                    INSERT INTO verse_fts(verse_fts, rowid, search_text)
                    VALUES ('delete', old.id, old.search_text);
                END;
                CREATE TRIGGER IF NOT EXISTS verses_au AFTER UPDATE OF arabic_text, search_text ON verses BEGIN
                    INSERT INTO verse_fts(verse_fts, rowid, search_text)
                    VALUES ('delete', old.id, old.search_text);
                    INSERT INTO verse_fts(rowid, search_text)
                    VALUES (new.id, new.search_text);
                END;
                """
            )
            conn.executemany(
                "INSERT OR IGNORE INTO surahs (surah_number) VALUES (?)",
                ((number,) for number in range(1, 115)),
            )
            conn.execute("PRAGMA user_version = 3")
        elif version == 1:
            # Upgrade existing databases without discarding their canonical text.
            conn.execute("DROP TRIGGER IF EXISTS verses_ai")
            conn.execute("DROP TRIGGER IF EXISTS verses_ad")
            conn.execute("DROP TRIGGER IF EXISTS verses_au")
            conn.execute("DROP TABLE IF EXISTS verse_fts")
            conn.execute("ALTER TABLE verses ADD COLUMN search_text TEXT NOT NULL DEFAULT ''")
            existing = conn.execute("SELECT id, arabic_text FROM verses").fetchall()
            conn.executemany(
                "UPDATE verses SET search_text=? WHERE id=?",
                ((normalize_arabic_for_search(row["arabic_text"]), row["id"])
                 for row in existing),
            )
            conn.executescript(
                """
                CREATE VIRTUAL TABLE verse_fts USING fts5(
                    search_text, content='verses', content_rowid='id'
                );
                CREATE TRIGGER verses_ai AFTER INSERT ON verses BEGIN
                    INSERT INTO verse_fts(rowid, search_text)
                    VALUES (new.id, new.search_text);
                END;
                CREATE TRIGGER verses_ad AFTER DELETE ON verses BEGIN
                    INSERT INTO verse_fts(verse_fts, rowid, search_text)
                    VALUES ('delete', old.id, old.search_text);
                END;
                CREATE TRIGGER verses_au AFTER UPDATE OF arabic_text, search_text ON verses BEGIN
                    INSERT INTO verse_fts(verse_fts, rowid, search_text)
                    VALUES ('delete', old.id, old.search_text);
                    INSERT INTO verse_fts(rowid, search_text)
                    VALUES (new.id, new.search_text);
                END;
                """
            )
            conn.execute("INSERT INTO verse_fts(verse_fts) VALUES ('rebuild')")
            conn.execute("PRAGMA user_version = 3")
        elif version == 2:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS content_sources (
                    dataset_key TEXT PRIMARY KEY,
                    edition TEXT NOT NULL,
                    source_name TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    license TEXT NOT NULL,
                    attribution TEXT NOT NULL,
                    text_type TEXT NOT NULL,
                    imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.execute("PRAGMA user_version = 3")

        current_version = conn.execute(
            "PRAGMA user_version"
        ).fetchone()[0]

        if current_version == 3:
            conn.execute(
                "ALTER TABLE hadith_entries ADD COLUMN source_record_id INTEGER"
            )
            conn.execute(
                "ALTER TABLE hadith_entries ADD COLUMN title TEXT"
            )
            conn.execute(
                "ALTER TABLE hadith_entries ADD COLUMN explanation TEXT"
            )
            conn.execute(
                "ALTER TABLE hadith_entries ADD COLUMN hints TEXT"
            )
            conn.execute(
                "ALTER TABLE hadith_entries ADD COLUMN arabic_text TEXT"
            )
            conn.execute(
                "ALTER TABLE hadith_entries ADD COLUMN source_attribution TEXT"
            )
            conn.execute(
                "ALTER TABLE hadith_entries ADD COLUMN original_order INTEGER"
            )
            conn.execute(
                "ALTER TABLE hadith_entries ADD COLUMN ar_version INTEGER"
            )

            conn.execute("""
                CREATE UNIQUE INDEX idx_hadith_source_record
                ON hadith_entries(collection_id, source_record_id)
                WHERE source_record_id IS NOT NULL
            """)

            conn.execute("""
                CREATE TABLE hadith_categories (
                    id INTEGER PRIMARY KEY,
                    collection_id INTEGER NOT NULL
                        REFERENCES hadith_collections(id),
                    source_category_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    num INTEGER NOT NULL DEFAULT 0,
                    parent_source_category_id INTEGER NOT NULL DEFAULT 0,
                    UNIQUE (collection_id, source_category_id)
                )
            """)

            conn.execute("""
                CREATE TABLE hadith_category_entries (
                    category_id INTEGER NOT NULL
                        REFERENCES hadith_categories(id),
                    hadith_entry_id INTEGER NOT NULL
                        REFERENCES hadith_entries(id),
                    PRIMARY KEY (category_id, hadith_entry_id)
                )
            """)

            conn.execute("""
                CREATE INDEX idx_hadith_categories_parent
                ON hadith_categories(
                    collection_id, parent_source_category_id
                )
            """)

            conn.execute(
                "PRAGMA user_version = 4"
            )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS content_sources (
                dataset_key TEXT PRIMARY KEY,
                edition TEXT NOT NULL,
                source_name TEXT NOT NULL,
                source_url TEXT NOT NULL,
                license TEXT NOT NULL,
                attribution TEXT NOT NULL,
                text_type TEXT NOT NULL,
                imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS surahs (
                surah_number INTEGER PRIMARY KEY CHECK (surah_number BETWEEN 1 AND 114),
                name_arabic TEXT,
                name_english TEXT,
                revelation_place TEXT,
                ayah_count INTEGER CHECK (ayah_count IS NULL OR ayah_count > 0)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS translation_editions (
                language_code TEXT NOT NULL,
                translator TEXT NOT NULL,
                source_name TEXT NOT NULL,
                translation_key TEXT NOT NULL,
                version TEXT NOT NULL,
                last_update TEXT,
                title TEXT NOT NULL,
                PRIMARY KEY (language_code, translator, source_name)
            )
            """
        )
        upsert_surahs(conn, SURAHS)
    return database if isinstance(database, str) else Path(database)


def upsert_surahs(
    conn: sqlite3.Connection, surahs: Iterable[Mapping[str, Any]]
) -> int:
    """Insert or update Surah metadata supplied by a trusted source."""
    rows = []
    for item in surahs:
        number = item.get("surah_number")
        if not isinstance(number, int) or not 1 <= number <= 114:
            raise ValidationError(f"Invalid Surah number: {number!r}")
        ayah_count = item.get("ayah_count")
        if ayah_count is not None and (
            not isinstance(ayah_count, int) or ayah_count < 1
        ):
            raise ValidationError(f"Invalid Ayah count for Surah {number}")
        rows.append((
            number, item.get("name_arabic"), item.get("name_english"),
            item.get("revelation_place"), ayah_count,
        ))
    conn.executemany(
        """
        INSERT INTO surahs
            (surah_number, name_arabic, name_english, revelation_place, ayah_count)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(surah_number) DO UPDATE SET
            name_arabic=excluded.name_arabic,
            name_english=excluded.name_english,
            revelation_place=excluded.revelation_place,
            ayah_count=excluded.ayah_count
        """,
        rows,
    )
    return len(rows)


def import_verses(
    conn: sqlite3.Connection, verses: Iterable[Mapping[str, Any]]
) -> int:
    """Import canonical Arabic verses without silently overwriting existing rows.

    Each item must contain surah_number, ayah_number, and arabic_text. The
    entire batch is validated before insertion and inserted in one transaction.
    """
    rows = []
    seen = set()
    for item in verses:
        surah = item.get("surah_number")
        ayah = item.get("ayah_number")
        text = item.get("arabic_text")
        if not isinstance(surah, int) or not 1 <= surah <= 114:
            raise ValidationError(f"Invalid Surah number: {surah!r}")
        if not isinstance(ayah, int) or ayah < 1:
            raise ValidationError(f"Invalid Ayah number: {ayah!r}")
        if not isinstance(text, str) or not text.strip():
            raise ValidationError(f"Missing Arabic text for {surah}:{ayah}")
        key = (surah, ayah)
        if key in seen:
            raise ValidationError(f"Duplicate verse in import batch: {surah}:{ayah}")
        seen.add(key)
        rows.append((surah, ayah, text))

    try:
        conn.execute("SAVEPOINT import_verses")
        conn.executemany(
            "INSERT INTO verses (surah_number, ayah_number, arabic_text, search_text) VALUES (?, ?, ?, ?)",
            [(surah, ayah, text, normalize_arabic_for_search(text))
             for surah, ayah, text in rows],
        )
        conn.execute("RELEASE SAVEPOINT import_verses")
    except sqlite3.IntegrityError as exc:
        conn.execute("ROLLBACK TO SAVEPOINT import_verses")
        conn.execute("RELEASE SAVEPOINT import_verses")
        if "UNIQUE" in str(exc):
            raise DuplicateVerseError(
                "At least one verse already exists; refusing to overwrite it."
            ) from exc
        raise DatabaseError(f"Verse import failed: {exc}") from exc
    return len(rows)


def get_verse(
    conn: sqlite3.Connection, surah_number: int, ayah_number: int
) -> sqlite3.Row | None:
    """Return one verse, or None when it has not been imported."""
    return conn.execute(
        """
        SELECT surah_number, ayah_number, arabic_text
        FROM verses WHERE surah_number = ? AND ayah_number = ?
        """,
        (surah_number, ayah_number),
    ).fetchone()


def get_surah_verses(
    conn: sqlite3.Connection, surah_number: int
) -> list[sqlite3.Row]:
    """Return all imported verses in a Surah, ordered by Ayah number."""
    if not isinstance(surah_number, int) or not 1 <= surah_number <= 114:
        raise ValidationError(f"Invalid Surah number: {surah_number!r}")
    return conn.execute(
        """
        SELECT surah_number, ayah_number, arabic_text
        FROM verses WHERE surah_number = ? ORDER BY ayah_number
        """,
        (surah_number,),
    ).fetchall()


def search_verses(
    conn: sqlite3.Connection, query: str, limit: int = 20
) -> list[sqlite3.Row]:
    """Search Arabic text or common Latin-letter Quranic transliterations with FTS5."""
    if not isinstance(query, str) or not query.strip():
        return []
    if not isinstance(limit, int) or not 1 <= limit <= 500:
        raise ValidationError("Search limit must be between 1 and 500.")
    search_query = query.strip()
    if not any("\u0600" <= char <= "\u06ff" for char in search_query):
        search_query = transliteration_to_arabic(search_query)
        if not search_query:
            return []
    else:
        search_query = normalize_arabic_for_search(search_query)

    try:
        return conn.execute(
            """
            SELECT v.surah_number, v.ayah_number, v.arabic_text
            FROM verse_fts f JOIN verses v ON v.id = f.rowid
            WHERE verse_fts MATCH ?
            ORDER BY rank LIMIT ?
            """,
            (search_query, limit),
        ).fetchall()
    except sqlite3.OperationalError as exc:
        raise ValidationError(
            "Search query is not valid FTS5 syntax. Try a simpler word or phrase."
        ) from exc
