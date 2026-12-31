# Translation JSON import format

The translation importer converts a normalized, source-attributed JSON file into
the local SQLite `translations` table. JSON is the interchange format; SQLite
remains the runtime database.

## Important requirements

- Import and verify the Arabic Quran dataset before importing translations.
- Every translation row must point to an existing Arabic verse by
  `surah_number` and `ayah_number`.
- Use the numbering in the source edition. Do not infer missing Ayah numbers
  from paragraph order or audio track IDs.
- A partial translation is valid. Include only the Surahs/Ayahs actually
  present in the source; absence means unavailable, not an invitation to fill
  in missing text.
- Preserve the source name, URL, translator, license and required attribution.
  Confirm that the license permits the intended redistribution before bundling
  imported content in a quran-cli release.
- The importer does not scrape websites, translate text, alter wording, or
  verify the religious accuracy of a translation.

## Version 1 JSON structure

Save UTF-8 JSON using this structure:

```json
{
  "format": "quran-cli.translation",
  "format_version": 1,
  "metadata": {
    "language_code": "nya",
    "translator": "Translator or edition name",
    "source_name": "Publisher or dataset name",
    "source_url": "https://publisher.example/dataset",
    "license": "Exact license or permission statement",
    "attribution": "Required attribution wording"
  },
  "verses": [
    {
      "surah_number": 1,
      "ayah_number": 1,
      "text": "Paste the exact translation text from the authorized source."
    },
    {
      "surah_number": 1,
      "ayah_number": 2,
      "text": "Paste the next verse exactly as published."
    }
  ]
}
```

The text strings above are format examples, not Quran translations. Replace
them with the exact text from the source. Do not include sample or placeholder
text in a production dataset.

## Import

From the repository root:

```bash
python -m quran_cli.import_translation path/to/chichewa.json
```

Use a custom database path when needed:

```bash
python -m quran_cli.import_translation path/to/chichewa.json --database data/quran.db
```

The default database path is `data/quran.db`.

The importer validates the JSON format, required source metadata, language tag,
Surah/Ayah number ranges, non-empty text, duplicate references, and the
existence of each corresponding Arabic verse. It validates the complete file
before inserting. Inserts run in a SQLite savepoint; a duplicate existing
translation or other integrity error rejects the batch rather than silently
overwriting data.

## Current limitations

- Version 1 imports verse-by-verse text only. It does not yet parse PDF, DOCX,
  HTML or TXT files; convert those sources to this JSON structure after
  checking the extracted text and verse boundaries.
- It does not import audio. Audio files and their Surah mapping remain a
  separate media workflow.
- It does not currently provide an update/replace operation. This is
  intentional to protect an existing translation from accidental overwrite.
- The importer requires Arabic verses to exist first, so a translation-only
  database cannot yet be used as a standalone import target.
