"""Quran Foundation Content Sync client for English word transliteration.

Only the approved Content Sync resource is cached locally. Raw provider data
must never be committed to this repository or distributed as a bundled file.
"""
from __future__ import annotations

import base64
import json
import os
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .database import DatabaseError

RESOURCE_FILTER = "word_by_word_transliterations:60"
RESOURCE_GROUP = "word_by_word_transliterations"
RESOURCE_ID = 60
ATTRIBUTION = "Quran data provided by Quran Foundation."
BASE_URLS = {
    "prelive": "https://apis-prelive.quran.foundation/content",
    "production": "https://apis.quran.foundation/content",
}
AUTH_URLS = {
    "prelive": "https://prelive-oauth2.quran.foundation",
    "production": "https://oauth2.quran.foundation",
}
SCOPE = "content.sync.read"
AUDIO_SCOPE = "content.audio.read"


class QuranFoundationError(DatabaseError):
    """Raised for authentication, API, or Content Sync contract errors."""


def _request_json(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    data: bytes | None = None,
    timeout: float = 30.0,
) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=data,
        headers={"User-Agent": "quran-cli/1.1", "Accept": "application/json", **(headers or {})},
        method="POST" if data is not None else "GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read(2048).decode("utf-8", "replace")
        raise QuranFoundationError(
            f"Quran Foundation returned HTTP {exc.code}: {detail}"
        ) from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise QuranFoundationError(f"Quran Foundation request failed: {exc}") from exc
    try:
        result = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise QuranFoundationError("Quran Foundation returned invalid JSON.") from exc
    if not isinstance(result, dict):
        raise QuranFoundationError("Quran Foundation returned an unexpected response.")
    return result


def _get_access_token(
    client_id: str, client_secret: str, environment: str, timeout: float,
    scope: str = SCOPE,
) -> str:
    auth_url = AUTH_URLS[environment] + "/oauth2/token"
    credentials = base64.b64encode(
        f"{client_id}:{client_secret}".encode("utf-8")
    ).decode("ascii")
    body = urllib.parse.urlencode({
        "grant_type": "client_credentials",
        "scope": scope,
    }).encode("ascii")
    payload = _request_json(
        auth_url,
        headers={
            "Authorization": f"Basic {credentials}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data=body,
        timeout=timeout,
    )
    token = payload.get("access_token")
    if not isinstance(token, str) or not token:
        raise QuranFoundationError("OAuth response did not contain an access_token.")
    return token


def _api_url(base_url: str, path: str) -> str:
    """Resolve provider-returned relative API paths against the same environment."""
    if path.startswith("https://"):
        if not path.startswith(base_url.split("/content")[0]):
            raise QuranFoundationError("Refusing a Content Sync URL outside the configured host.")
        return path
    if path.startswith("/api/"):
        return base_url + path
    return base_url.rstrip("/") + "/" + path.lstrip("/")


def _api_get(
    base_url: str, path: str, client_id: str, token: str, timeout: float
) -> dict[str, Any]:
    return _request_json(
        _api_url(base_url, path),
        headers={"x-client-id": client_id, "x-auth-token": token},
        timeout=timeout,
    )


def _audio_credentials(timeout: float):
    client_id = os.environ.get("QF_CLIENT_ID")
    client_secret = os.environ.get("QF_CLIENT_SECRET")
    environment = os.environ.get("QF_ENV", "production")
    if not client_id or not client_secret:
        raise QuranFoundationError(
            "Set QF_CLIENT_ID and QF_CLIENT_SECRET to use Quran Foundation audio."
        )
    if environment not in BASE_URLS:
        raise QuranFoundationError("QF_ENV must be 'production' or 'prelive'.")
    base_url = BASE_URLS[environment]
    token = _get_access_token(
        client_id, client_secret, environment, timeout, scope=AUDIO_SCOPE
    )
    return client_id, base_url, token


def fetch_audio_recitations(*, timeout: float = 30.0) -> list[dict[str, Any]]:
    """Fetch ayah-by-ayah recitations using the dedicated audio read scope."""
    client_id, base_url, token = _audio_credentials(timeout)
    payload = _api_get(
        base_url, "/api/v4/resources/recitations?language=en",
        client_id, token, timeout,
    )
    rows = payload.get("recitations")
    if not isinstance(rows, list):
        raise QuranFoundationError(
            "Quran Foundation recitation catalogue did not contain a recitations list."
        )
    return [row for row in rows if isinstance(row, dict) and isinstance(row.get("id"), int)]


def fetch_recitation_audio(
    recitation_id: int,
    *,
    verse_key: str | None = None,
    chapter_number: int | None = None,
    timeout: float = 30.0,
) -> list[dict[str, Any]]:
    """Fetch audio file URLs for one Ayah or a complete Surah."""
    if (verse_key is None) == (chapter_number is None):
        raise QuranFoundationError("Specify exactly one of verse_key or chapter_number.")
    if not isinstance(recitation_id, int) or recitation_id < 1:
        raise QuranFoundationError("Recitation ID must be a positive integer.")
    if verse_key is not None and not __import__("re").fullmatch(r"\d{1,3}:\d{1,3}", verse_key):
        raise QuranFoundationError("Invalid verse key; use SURAH:AYAH.")
    if chapter_number is not None and not 1 <= chapter_number <= 114:
        raise QuranFoundationError("Chapter number must be between 1 and 114.")

    client_id, base_url, token = _audio_credentials(timeout)
    query = {"verse_key": verse_key} if verse_key is not None else {"chapter_number": chapter_number}
    path = f"/api/v4/quran/recitations/{recitation_id}?" + urllib.parse.urlencode(query)
    payload = _api_get(base_url, path, client_id, token, timeout)
    files = payload.get("audio_files", payload.get("audioFiles"))
    if not isinstance(files, list) or not files:
        raise QuranFoundationError("Quran Foundation returned no audio files for that reference.")
    normalized = []
    for item in files:
        if not isinstance(item, dict) or not isinstance(item.get("url"), str):
            continue
        url = item["url"]
        if url.startswith("//"):
            url = "https:" + url
        elif url.startswith("/"):
            url = "https://verses.quran.foundation" + url
        elif not url.startswith(("https://", "http://")):
            url = "https://verses.quran.foundation/" + url.lstrip("/")
        normalized.append({**item, "url": url})
    if not normalized:
        raise QuranFoundationError("Quran Foundation audio response contained no valid URLs.")
    return normalized


def _ensure_tables(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS qf_transliteration_words (
            id INTEGER PRIMARY KEY,
            verse_key TEXT,
            position INTEGER,
            char_type_name TEXT,
            text TEXT NOT NULL,
            language_name TEXT NOT NULL,
            payload TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_qf_transliteration_verse
            ON qf_transliteration_words(verse_key, position);
        CREATE TABLE IF NOT EXISTS qf_content_sync_state (
            resource_filter TEXT PRIMARY KEY,
            sync_token TEXT,
            last_successful_sync TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS qf_transliteration_ayahs (
            verse_key TEXT PRIMARY KEY,
            text TEXT NOT NULL
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS qf_transliteration_fts USING fts5(
            verse_key UNINDEXED,
            text,
            tokenize='unicode61 remove_diacritics 2'
        );
    """)
    indexed = conn.execute(
        "SELECT COUNT(*) FROM qf_transliteration_ayahs"
    ).fetchone()[0]
    words = conn.execute(
        "SELECT COUNT(DISTINCT verse_key) FROM qf_transliteration_words "
        "WHERE verse_key IS NOT NULL AND char_type_name='word'"
    ).fetchone()[0]
    if indexed != words:
        _refresh_ayah_search_index(conn)


def _refresh_ayah_search_index(conn: sqlite3.Connection) -> None:
    """Build source-preserving Ayah rows and a normalized Latin search index."""
    import re
    import unicodedata

    rows = conn.execute("""
        SELECT verse_key, text
        FROM qf_transliteration_words
        WHERE verse_key IS NOT NULL AND char_type_name='word'
        ORDER BY
            CAST(substr(verse_key, 1, instr(verse_key, ':') - 1) AS INTEGER),
            CAST(substr(verse_key, instr(verse_key, ':') + 1) AS INTEGER),
            position, id
    """).fetchall()
    ayahs: dict[str, list[str]] = {}
    for row in rows:
        ayahs.setdefault(row["verse_key"], []).append(row["text"])

    conn.execute("DELETE FROM qf_transliteration_ayahs")
    conn.execute("DELETE FROM qf_transliteration_fts")
    for verse_key, words in ayahs.items():
        source_text = " ".join(words)
        searchable_words = []
        for word in words:
            normalized = unicodedata.normalize("NFKD", word.casefold())
            normalized = normalized.encode("ascii", "ignore").decode("ascii")
            tokens = re.findall(r"[a-z0-9]+", normalized)
            # Quran Foundation's connected article spelling "l-lahi"
            # should also be discoverable with the familiar query "Allah".
            if tokens == ["l", "lahi"]:
                tokens = ["allahi"]
            searchable_words.extend(tokens)
        conn.execute(
            "INSERT INTO qf_transliteration_ayahs(verse_key, text) VALUES (?, ?)",
            (verse_key, source_text),
        )
        conn.execute(
            "INSERT INTO qf_transliteration_fts(verse_key, text) VALUES (?, ?)",
            (verse_key, " ".join(searchable_words)),
        )


def search_transliteration(
    conn: sqlite3.Connection, query: str, limit: int = 20
) -> list[sqlite3.Row]:
    """Search cached provider transliteration with indexed Latin-token matching."""
    import re
    import unicodedata

    if not isinstance(query, str) or not query.strip():
        return []
    if not isinstance(limit, int) or not 1 <= limit <= 500:
        raise QuranFoundationError("Search limit must be between 1 and 500.")
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='qf_transliteration_fts'"
    ).fetchone()
    if exists is None:
        raise QuranFoundationError(
            "No cached transliteration is available. Run: quran-cli sync"
        )
    normalized = unicodedata.normalize("NFKD", query.casefold())
    normalized = normalized.encode("ascii", "ignore").decode("ascii")
    tokens = re.findall(r"[a-z0-9]+", normalized)
    if not tokens:
        raise QuranFoundationError("Search query must contain Latin letters or digits.")
    phrase = '"' + " ".join(tokens).replace('"', '""') + '"*'
    try:
        return conn.execute("""
            SELECT ayahs.verse_key, ayahs.text
            FROM qf_transliteration_fts AS search
            JOIN qf_transliteration_ayahs AS ayahs
              ON ayahs.verse_key = search.verse_key
            WHERE qf_transliteration_fts MATCH ?
            ORDER BY rank
            LIMIT ?
        """, (phrase, limit)).fetchall()
    except sqlite3.OperationalError as exc:
        raise QuranFoundationError(
            "Transliteration search query could not be parsed. Try a simpler phrase."
        ) from exc


def _validate_record(record: dict[str, Any]) -> tuple:
    text = record.get("text")
    language = record.get("language_name")
    if not isinstance(text, str) or not text.strip():
        raise QuranFoundationError("A transliteration record has no text.")
    if language != "english":
        raise QuranFoundationError(
            f"Expected English transliteration resource; received {language!r}."
        )
    verse_key = record.get("verse_key")
    position = record.get("position")
    if verse_key is not None and (
        not isinstance(verse_key, str) or not __import__("re").fullmatch(r"\d{1,3}:\d{1,3}", verse_key)
    ):
        raise QuranFoundationError(f"Invalid verse key in transliteration record: {verse_key!r}")
    if position is not None and (not isinstance(position, int) or position < 1):
        raise QuranFoundationError("Invalid word position in transliteration record.")
    return (
        int(record["id"]), verse_key, position, record.get("char_type_name"),
        text, language, json.dumps(record, ensure_ascii=False, separators=(",", ":")),
    )


def _replace_snapshot(conn: sqlite3.Connection, records: list[dict[str, Any]]) -> None:
    rows = [_validate_record(row) for row in records]
    conn.execute("DELETE FROM qf_transliteration_words")
    conn.executemany("""
        INSERT INTO qf_transliteration_words
            (id, verse_key, position, char_type_name, text, language_name, payload)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, rows)
    _refresh_ayah_search_index(conn)


def _apply_mutation(conn: sqlite3.Connection, mutation: dict[str, Any]) -> None:
    kind = mutation.get("type")
    group = mutation.get("resource_group")
    resource_id = mutation.get("resource_id")
    if group != RESOURCE_GROUP or int(resource_id or 0) != RESOURCE_ID:
        return
    if kind in {"RESOURCE_CREATE", "RESOURCE_INVALIDATE"}:
        snapshot_url = mutation.get("snapshot_url")
        if not snapshot_url:
            raise QuranFoundationError(f"{kind} did not include snapshot_url.")
        raise QuranFoundationError(
            "Snapshot mutations must be fetched by the sync coordinator."
        )
    if kind == "RESOURCE_DELETE":
        conn.execute("DELETE FROM qf_transliteration_words")
    elif kind in {"ROW_CREATE", "ROW_UPDATE"}:
        data = mutation.get("data")
        if not isinstance(data, dict):
            raise QuranFoundationError(f"{kind} did not include a complete row.")
        row = _validate_record(data)
        conn.execute("""
            INSERT INTO qf_transliteration_words
                (id, verse_key, position, char_type_name, text, language_name, payload)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                verse_key=excluded.verse_key, position=excluded.position,
                char_type_name=excluded.char_type_name, text=excluded.text,
                language_name=excluded.language_name, payload=excluded.payload
        """, row)
    elif kind == "ROW_DELETE":
        key = mutation.get("record_key")
        if key is not None:
            conn.execute("DELETE FROM qf_transliteration_words WHERE id=?", (int(key),))


def sync_transliteration(
    database: str | Path,
    *,
    client_id: str | None = None,
    client_secret: str | None = None,
    environment: str | None = None,
    timeout: float = 30.0,
) -> dict[str, Any]:
    """Bootstrap or incrementally sync approved English transliteration resource 60.

    Sync token and rows are committed together. A failed page/snapshot leaves the
    previous local cache and checkpoint intact.
    """
    client_id = client_id or os.environ.get("QF_CLIENT_ID")
    client_secret = client_secret or os.environ.get("QF_CLIENT_SECRET")
    environment = environment or os.environ.get("QF_ENV", "production")
    if not client_id or not client_secret:
        raise QuranFoundationError(
            "Set QF_CLIENT_ID and QF_CLIENT_SECRET in your shell environment."
        )
    if environment not in BASE_URLS:
        raise QuranFoundationError("QF_ENV must be 'prelive' or 'production'.")
    if timeout <= 0:
        raise QuranFoundationError("Timeout must be greater than zero.")

    token = _get_access_token(client_id, client_secret, environment, timeout)
    base_url = BASE_URLS[environment]
    path = "/api/v4/resources/sync"
    params = {"resources": RESOURCE_FILTER, "per_page": "100"}
    conn = sqlite3.connect(str(database))
    conn.row_factory = sqlite3.Row
    try:
        _ensure_tables(conn)
        state = conn.execute(
            "SELECT sync_token FROM qf_content_sync_state WHERE resource_filter=?",
            (RESOURCE_FILTER,),
        ).fetchone()
        bootstrap = state is None or not state["sync_token"]
        params["bootstrap"] = "true" if bootstrap else "false"
        if not bootstrap:
            params["sync_token"] = state["sync_token"]
        query = urllib.parse.urlencode(params)
        current_url = path + "?" + query
        pages: list[dict[str, Any]] = []
        while current_url:
            page = _api_get(base_url, current_url, client_id, token, timeout)
            pages.append(page)
            sync_obj = page.get("sync")
            if not isinstance(sync_obj, dict):
                raise QuranFoundationError(
                    "Content Sync response did not contain a valid 'sync' object."
                )
            current_url = (
                sync_obj.get("next_page_url")
                if sync_obj.get("has_more")
                else None
            )

        # Fetch all full snapshots before mutating the local transaction.
        snapshots: list[list[dict[str, Any]]] = []
        mutations: list[dict[str, Any]] = []
        next_sync_token = None
        for page in pages:
            sync_obj = page.get("sync")
            if not isinstance(sync_obj, dict):
                raise QuranFoundationError(
                    "Content Sync response did not contain a valid 'sync' object."
                )
            page_mutations = sync_obj.get("mutations", [])
            if not isinstance(page_mutations, list):
                raise QuranFoundationError(
                    "Content Sync response contains an invalid mutations list."
                )
            mutations.extend(page_mutations)
            if sync_obj.get("next_sync_token"):
                next_sync_token = sync_obj["next_sync_token"]
        for mutation in mutations:
            if (
                mutation.get("resource_group") == RESOURCE_GROUP
                and int(mutation.get("resource_id") or 0) == RESOURCE_ID
                and mutation.get("type") in {"RESOURCE_CREATE", "RESOURCE_INVALIDATE"}
            ):
                snapshot_url = mutation.get("snapshot_url")
                if not snapshot_url:
                    raise QuranFoundationError("Resource snapshot URL is missing.")
                snapshot = _api_get(base_url, snapshot_url, client_id, token, timeout)
                records = snapshot.get("records")
                if not isinstance(records, list):
                    raise QuranFoundationError("Snapshot did not contain a records array.")
                snapshots.append(records)

        conn.execute("BEGIN")
        if snapshots:
            _replace_snapshot(conn, snapshots[-1])
        else:
            for mutation in mutations:
                _apply_mutation(conn, mutation)
        _refresh_ayah_search_index(conn)
        if environment == "production":
            covered_ayahs = conn.execute("""
                SELECT COUNT(DISTINCT verse_key)
                FROM qf_transliteration_words
                WHERE verse_key IS NOT NULL AND char_type_name='word'
            """).fetchone()[0]
            if covered_ayahs != 6236:
                raise QuranFoundationError(
                    "Production transliteration cache is incomplete: "
                    f"found {covered_ayahs:,}/6,236 Ayahs. "
                    "The sync checkpoint was not advanced."
                )
        if not next_sync_token:
            raise QuranFoundationError("Final sync page did not provide next_sync_token.")
        now = datetime.now(timezone.utc).isoformat()
        conn.execute("""
            INSERT INTO qf_content_sync_state(resource_filter, sync_token, last_successful_sync)
            VALUES (?, ?, ?)
            ON CONFLICT(resource_filter) DO UPDATE SET
                sync_token=excluded.sync_token,
                last_successful_sync=excluded.last_successful_sync
        """, (RESOURCE_FILTER, next_sync_token, now))
        conn.commit()
        count = conn.execute("SELECT COUNT(*) FROM qf_transliteration_words").fetchone()[0]
        return {
            "records": count,
            "pages": len(pages),
            "bootstrapped": bootstrap,
            "last_successful_sync": now,
            "attribution": ATTRIBUTION,
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_verse_transliteration(
    conn: sqlite3.Connection, surah_number: int, ayah_number: int
) -> str | None:
    """Return one reconstructed ayah, preserving provider word spelling and order."""
    rows = conn.execute("""
        SELECT text FROM qf_transliteration_words
        WHERE verse_key=? AND char_type_name='word'
        ORDER BY position, id
    """, (f"{surah_number}:{ayah_number}",)).fetchall()
    if not rows:
        return None
    return " ".join(row[0] for row in rows)
