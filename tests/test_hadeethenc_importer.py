import sqlite3

import pytest

from quran_cli.database import (
    DatabaseError,
    ValidationError,
    connect,
    initialize_database,
)

from quran_cli.import_hadeethenc import (
    DATASET_KEY,
    import_hadeethenc,
    open_source_database,
    validate_source_records,
    validate_source_schema,
)


@pytest.fixture
def source_database(tmp_path):
    path = tmp_path / "hadeethenc.sqlite"
    conn = sqlite3.connect(path)

    conn.executescript("""
        CREATE TABLE hadeeths (
            id INTEGER PRIMARY KEY,
            title TEXT,
            hadeeth TEXT,
            explanation TEXT,
            hints TEXT,
            hadeeth_ar TEXT,
            grade TEXT,
            attribution TEXT,
            tarteeb INTEGER NOT NULL DEFAULT 0,
            ar_version INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE categories (
            id INTEGER PRIMARY KEY,
            title TEXT,
            num INTEGER NOT NULL DEFAULT 0,
            parent_id INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE category_hadeeth (
            id INTEGER,
            category_id INTEGER NOT NULL,
            hadeeth_id INTEGER NOT NULL
        );
    """)

    conn.execute("""
        INSERT INTO hadeeths VALUES (
            1751, 'Test Hadith', 'English Hadith text',
            'Explanation text', '{"hint":"example"}',
            'نص الحديث العربي', 'Authentic',
            'Narrated by Bukhari', 1, 1
        )
    """)

    conn.execute("""
        INSERT INTO categories VALUES
            (10, 'Prayer', 1, 0),
            (11, 'Voluntary Prayer', 1, 10)
    """)

    conn.execute("""
        INSERT INTO category_hadeeth VALUES
            (1, 10, 1751),
            (2, 11, 1751)
    """)

    conn.commit()
    conn.close()

    return path


@pytest.fixture
def target_database(tmp_path):
    path = tmp_path / "quran-test.db"
    initialize_database(path)
    return path


def test_import_hadeethenc_success(source_database, target_database):
    source = open_source_database(source_database)
    target = connect(target_database)

    try:
        result = import_hadeethenc(target, source)

        assert result == (1, 2, 2)

        collection = target.execute(
            "SELECT * FROM hadith_collections WHERE collection_key = ?",
            (DATASET_KEY,),
        ).fetchone()

        assert collection is not None

        hadith = target.execute(
            "SELECT * FROM hadith_entries WHERE collection_id = ?",
            (collection["id"],),
        ).fetchone()

        assert hadith is not None
        assert hadith["source_record_id"] == 1751
        assert hadith["title"] == "Test Hadith"
        assert hadith["text"] == "English Hadith text"
        assert hadith["arabic_text"] == "نص الحديث العربي"
        assert hadith["grading"] == "Authentic"
        assert hadith["source_attribution"] == "Narrated by Bukhari"
        assert hadith["narrator"] is None
        assert hadith["hints"] == '{"hint":"example"}'

        category_count = target.execute(
            "SELECT COUNT(*) FROM hadith_categories"
        ).fetchone()[0]

        relationship_count = target.execute(
            "SELECT COUNT(*) FROM hadith_category_entries"
        ).fetchone()[0]

        assert category_count == 2
        assert relationship_count == 2

    finally:
        source.close()
        target.close()


def test_duplicate_import_is_rejected(source_database, target_database):
    source = open_source_database(source_database)
    target = connect(target_database)

    try:
        import_hadeethenc(target, source)

        with pytest.raises(DatabaseError, match="already registered"):
            import_hadeethenc(target, source)

        count = target.execute(
            "SELECT COUNT(*) FROM hadith_entries"
        ).fetchone()[0]

        assert count == 1

    finally:
        source.close()
        target.close()


def test_invalid_source_schema_is_rejected(tmp_path):
    path = tmp_path / "invalid.sqlite"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE hadeeths (id INTEGER PRIMARY KEY)")
    conn.commit()
    conn.close()

    source = open_source_database(path)

    try:
        with pytest.raises(ValidationError, match="missing tables"):
            validate_source_schema(source)
    finally:
        source.close()


def test_empty_hadith_text_is_rejected(source_database):
    writable = sqlite3.connect(source_database)

    writable.execute(
        "UPDATE hadeeths SET hadeeth = '' WHERE id = 1751"
    )

    writable.commit()
    writable.close()

    source = open_source_database(source_database)

    try:
        with pytest.raises(ValidationError):
            validate_source_records(source)

    finally:
        source.close()


def test_invalid_category_relationship_is_rejected(source_database):
    writable = sqlite3.connect(source_database)

    writable.execute(
        """
        INSERT INTO category_hadeeth
            (id, category_id, hadeeth_id)
        VALUES (99, 10, 999999)
        """
    )

    writable.commit()
    writable.close()

    source = open_source_database(source_database)

    try:
        with pytest.raises(ValidationError):
            validate_source_records(source)

    finally:
        source.close()



def test_circular_category_hierarchy_is_rejected(source_database):
    writable = sqlite3.connect(source_database)

    # Create a cycle: category 10 -> 11 -> 10.
    writable.execute(
        "UPDATE categories SET parent_id = 11 WHERE id = 10"
    )
    writable.execute(
        "UPDATE categories SET parent_id = 10 WHERE id = 11"
    )

    writable.commit()
    writable.close()

    source = open_source_database(source_database)

    try:
        with pytest.raises(
            ValidationError,
            match="Circular category hierarchy",
        ):
            validate_source_records(source)
    finally:
        source.close()


def test_import_failure_rolls_back_changes(source_database, target_database):
    source = open_source_database(source_database)
    target = connect(target_database)

    try:
        target.execute("""
            CREATE TRIGGER force_hadith_failure
            BEFORE INSERT ON hadith_entries
            BEGIN
                SELECT RAISE(ABORT, 'forced test failure');
            END;
        """)

        with pytest.raises(sqlite3.IntegrityError):
            import_hadeethenc(target, source)

        collections = target.execute(
            "SELECT COUNT(*) FROM hadith_collections"
        ).fetchone()[0]

        entries = target.execute(
            "SELECT COUNT(*) FROM hadith_entries"
        ).fetchone()[0]

        categories = target.execute(
            "SELECT COUNT(*) FROM hadith_categories"
        ).fetchone()[0]

        assert collections == 0
        assert entries == 0
        assert categories == 0

    finally:
        source.close()
        target.close()
