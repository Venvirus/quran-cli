# Offline database foundation

```text
quran-cli/
├── quran_cli/
│   ├── __init__.py
│   └── database.py
├── tests/
│   └── test_database.py
└── data/
    └── quran.db   # generated locally; do not commit the database file
```

## Design

- SQLite is stored on each user's device. The application does not require a
  hosted database or a running backend.
- `initialize_database()` creates the schema and reserves Surah
  records 1–114. Verified names and Ayah counts can be imported from a
  documented source later.
- Arabic Quran text is stored separately from translations, Tafsir, Hadith,
  and audio metadata.
- Verse imports are validated and atomic. Existing verses are never silently
  overwritten.
- FTS5 indexes a normalized Arabic search field. Harakat and tatweel are removed from the search representation so unvocalized queries can match vocalized text; the original `arabic_text` is preserved unchanged. Schema version 2 migrates existing version 1 databases and rebuilds the index.
- Source, license, and attribution fields are included for translated and
  explanatory content. Populate them from the provider's actual metadata.

## Quick start

```python
from quran_cli.database import (
    initialize_database,
    open_database,
    import_verses,
    get_verse,
    search_verses,
)

initialize_database("data/quran.db")

with open_database("data/quran.db") as conn:
    import_verses(conn, [
        {
            "surah_number": 1,
            "ayah_number": 1,
            "arabic_text": "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ",
        }
    ])
    print(dict(get_verse(conn, 1, 1)))
    print([dict(row) for row in search_verses(conn, "بسم")])
```

The example verse is illustrative test data, not a bundled Quran dataset.

## Run tests

From the repository root:

```sh
python -m unittest discover -s tests -v
```

## Data policy

Do not bundle or redistribute a provider's dataset until its license and
redistribution terms have been checked. Preserve source identifiers,
edition/version information, attribution, and license text when supplied.
The existing root-level `quran.json` remains the audio catalogue and
must not be repurposed as Quran text or renumbered.
