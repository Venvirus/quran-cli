# Importing the Tanzil Uthmani Quran text

The project includes an importer for the official Tanzil text export. Tanzil
states that its Quran text may be copied and distributed verbatim, but the text
must not be changed. Applications must clearly identify Tanzil Project, link
to Tanzil, and include the complete copyright notice. Read the current terms
before each release:

- Download: https://tanzil.net/download/
- Text license: https://tanzil.net/docs/text_license
- Updates: https://tanzil.net/updates/

## 1. Download the source file

On the official Tanzil download page:

1. Select **Uthmani** as the Quran text type.
2. Select **Text (with aya numbers)** as the output format.
3. Review the optional marks/signs settings and retain the downloaded file
   unchanged.
4. Read and accept Tanzil's terms, then download the UTF-8 text file.

The importer expects each data row to have this structure:

```text
surah_number|ayah_number|verbatim Arabic verse text
```

The downloaded copyright comment block may remain in the file; comment lines
beginning with `#` are skipped by the parser. Other malformed lines are
rejected. Do not manually edit the Arabic verse lines.

## 2. Import

From the repository root:

```bash
python -m quran_cli init
python -m quran_cli.import_tanzil /path/to/the-downloaded-tanzil-file.txt --confirm-uthmani
```

To use a different database:

```bash
python -m quran_cli.import_tanzil /path/to/tanzil.txt --database data/tanzil.db --confirm-uthmani
```

The importer requires all 114 Surahs and the standard 6,236-Ayah numbering
distribution. It rejects duplicate, missing, out-of-range, blank, or malformed
records. It stores the Tanzil source, edition, license terms, and full
copyright notice in the database provenance table.

The importer requires the explicit `--confirm-uthmani` acknowledgement because
it cannot infer the selected text type from the row structure alone. It does
not alter verse text. Search normalization is stored in a separate SQLite
field and is never substituted for the canonical displayed text. Because
Tanzil prohibits changing its text, obtain clarification from Tanzil before
redistributing a prebuilt database that also contains a derived normalized
search field. The database import is atomic; use a new, empty database for a
different edition.

## 3. Attribution and redistribution

Any release containing this text must retain the full Tanzil copyright notice
and identify/link to Tanzil Project. Do not edit, normalize, re-spell, or
otherwise transform the canonical verse text. Do not treat a normalized search
index as a replacement for the original source text.

The importer validates file structure and numbering; it does not independently
certify the accuracy of the downloaded file. Before publishing a database
release, compare the imported text against the source export and perform
independent review of the edition and file integrity.
