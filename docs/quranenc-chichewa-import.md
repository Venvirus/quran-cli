# QuranEnc Chichewa import

The project includes a dedicated adapter for the QuranEnc edition
**Chichewa Translation — Khalid Ibrahim Batyala**, translation key
`chichewa_betala`, language code `nya`.

Source edition: <https://quranenc.com/en/browse/chichewa_betala>

## Import

First import and verify the complete Arabic Quran text into `data/quran.db`.
Then run from the repository root:

```bash
python -m quran_cli.import_quranenc_chichewa
```

Use another database or a longer HTTP timeout if required:

```bash
python -m quran_cli.import_quranenc_chichewa --database data/quran.db --timeout 45
```

The adapter uses only Python's standard library. It fetches current edition
metadata from QuranEnc's translations-list endpoint, then downloads each of
the 114 Surah responses from:

`https://quranenc.com/api/v1/translation/sura/chichewa_betala/{surah_number}`

It uses bounded HTTP timeouts and retries transient network/JSON failures.
It does not scrape HTML or infer verse numbers from display order.

## Validation performed

Before any inserts, the importer requires:

- Exactly 114 Surah responses.
- The canonical per-Surah Ayah counts, totaling 6,236.
- Every reference from 1:1 through 114:6 according to the canonical Surah
  lengths, with no missing or duplicate references.
- Each response's Surah number to match the requested Surah.
- Non-empty translation text and valid footnote types.
- Every one of the 6,236 translation references to exist in the local Arabic
  `verses` table.

The import runs inside a SQLite savepoint. Existing QuranEnc Chichewa data is
not overwritten. After commit, the command checks SQLite integrity, foreign
keys, translation row count, and footnote row count. The expected result is
6,236 translation rows and 6,236 footnote rows.

## Preservation and provenance

The translation and footnotes are stored as returned by the API. The adapter
does not trim, normalize, translate, rewrite, or remove footnote markers.
Footnotes are stored in the separate `translation_footnotes` table and linked
to their corresponding translation row. Edition metadata (translation key,
version, last update and title) is stored in `translation_editions`.

The `translations` rows use language code `nya`, translator
`Khalid Ibrahim Batyala`, publisher `QuranEnc.com`, and the QuranEnc source
URL. The attribution field includes the edition version and source.

QuranEnc's republication terms require unmodified content, clear publisher and
source identification, edition version identification, and updates when a
new edition is issued. Review the current terms before redistributing a
database or release:

- <https://quranenc.com/en/home/about/publishing>
- <https://quranenc.com/en/home/api>

The translation is a human rendering of Quranic meanings and should not be
represented as the Arabic Quran itself or as error-free. Report translation
notes to QuranEnc through its official feedback channels.

## Re-importing and updating

This first importer intentionally refuses to overwrite an edition already
present in the database. For a new upstream version, preserve the existing
database, import into a clean copy, validate it, and compare the edition
metadata and content before replacing a local dataset. An automated update or
merge workflow should be implemented separately so that updates cannot
silently alter existing user data.

## Tests

Run:

```bash
pytest -q
```

The test suite uses synthetic fixtures for the full 6,236-reference structure;
it does not claim that the live QuranEnc server was contacted during tests.
Run the importer itself to validate the currently served upstream dataset.
