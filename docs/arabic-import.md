# Arabic Quran dataset import format

The Arabic importer accepts a complete dataset in UTF-8 JSON. It is deliberately
strict: it requires all 114 Surahs and the standard 6,236-Ayah numbering
distribution. It rejects gaps, duplicates, out-of-range references, blank text,
and records without Arabic-script characters.

## JSON envelope

```json
{
  "format": "quran-cli.arabic",
  "format_version": 1,
  "metadata": {
    "dataset_key": "provider-edition-version",
    "edition": "Exact edition or orthography identifier",
    "source_name": "Publisher or data provider",
    "source_url": "https://provider.example/dataset",
    "license": "Exact license or permission statement",
    "attribution": "Required attribution text",
    "text_type": "uthmani"
  },
  "verses": [
    {
      "surah_number": 1,
      "ayah_number": 1,
      "arabic_text": "..."
    }
  ]
}
```

The example verse text is a placeholder, not Quran text. Replace it only with
content obtained from a verified source and preserve that source's exact text.

## Import

Initialize the local database, then import the complete dataset:

```bash
python -m quran_cli init
python -m quran_cli.import_arabic path/to/arabic-quran.json
```

Use a separate empty database for a different Arabic edition. The importer
refuses to mix a dataset into a database that already contains verses, and it
does not overwrite existing content. Verse records, source provenance and
Surah Ayah counts are committed atomically.

## Integrity and licensing

- The importer validates numbering and completeness; it does **not** certify
  the religious correctness of the source text.
- Human verification against a recognized Mushaf and the provider's edition
  documentation remains mandatory before release.
- The source URL, license and attribution are stored in SQLite.
- A license field is provenance, not proof that redistribution is permitted.
  Obtain explicit permission where required before distributing the dataset.
- No Quran text is bundled with this repository by this importer.
