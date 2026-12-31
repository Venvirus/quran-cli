<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:0f766e,100:14b8a6&height=140&section=header"/>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Quran-CLI%20Player-0d9488?style=for-the-badge"/>
  <img src="https://img.shields.io/badge/Terminal-Powered-black?style=for-the-badge"/>
  <img src="https://img.shields.io/badge/Status-Development-success?style=for-the-badge"/>
</p>

<br/>

<h1 align="center">🕌 Quran CLI</h1>

<p align="center">
An offline-first Quran, translation, Tafsir and Hadith command-line application
for Linux and Termux.
</p>

## Project status

The repository currently contains two complementary parts:

- **Existing audio player:** the original terminal player remains available,
  with 72 Chichewa audio entries, autoplay, pause/resume and `mpv` playback.
  This is a partial audio collection, not a complete Quran audio library.
- **Offline reader and data layer:** the `feature/offline-quran-database`
  branch adds a local SQLite database, Quran reading commands, translation
  support and an initial Hadith collection workflow.

The reader is under active development. It is not yet a one-command,
first-run installer: users must initialize the database and import the
verified datasets they want to use. No Quran or Hadith content database is
bundled in the repository.

## Current capabilities

### Quran reader and database

- Initialize a local SQLite database.
- List all 114 Surahs with English and Arabic names, revelation place,
  expected Ayah count and imported Ayah count.
- Read an individual verse or all imported verses in a Surah.
- Search imported Arabic verse text using SQLite FTS5.
- Store Quran text separately from translations and audio metadata.
- Track dataset source, edition, license and attribution metadata.

A newly initialized database contains Surah metadata slots, not Quran verse
text. Reading commands display only content that has actually been imported.

### Translation support

- Import verified translations through the documented JSON import format.
- Validate verse references and reject duplicate entries.
- List installed translation editions.
- Display an imported translation alongside Arabic verse text.
- Search imported translation text and filter by language.

The current database includes the QuranEnc Chichewa importer workflow.
Translation content is not bundled in the Git repository.

### Hadith support

- Import the HadeethEnc English SQLite dataset using the dedicated importer.
- Validate source tables, records, category hierarchy and relationships.
- Store Hadith text, Arabic text, grading, explanation, categories and
  source attribution in SQLite.
- List imported Hadith collections.
- Read a Hadith by its source reference.

Hadith search and additional collections are not implemented yet. The
importer expects a separately obtained HadeethEnc SQLite source file.

### Existing audio player

- Chichewa audio collection (72 entries)
- Autoplay next track
- Pause and resume playback
- Terminal interface
- Audio playback using `mpv`
- Linux and Termux support

The original audio player remains separate from the new Quran text database.
Automatic audio-to-Surah integration is still planned.

## Offline data architecture

- **Arabic Quran text:** canonical verse records imported from a verified
  source; original text is preserved.
- **Translations:** separate verse-level records with language, translator,
  source, license and attribution metadata.
- **Hadith:** separate collections, entries, categories and source metadata.
- **Tafsir:** planned; no Tafsir dataset or reader is currently included.
- **Audio:** existing player and audio metadata remain separate from Quran text.
- **Storage:** local SQLite database; no hosted database service is required.

See [database architecture](docs/database.md),
[Tanzil import guide](docs/tanzil-import.md),
[Arabic dataset import format](docs/arabic-import.md),
[translation import format](docs/translation-import.md), and
[reader CLI guide](docs/reader-cli.md).

### Initialize and explore the reader

Initialize the database and list the 114 Surahs:

```bash
python -m quran_cli init
python -m quran_cli surah list
```

Read an imported verse or Surah:

```bash
python -m quran_cli read 1:1
python -m quran_cli surah read 1
```

Display an imported translation:

```bash
python -m quran_cli read 1:1 --language nya
```

List available translations and search their text:

```bash
python -m quran_cli translation list
python -m quran_cli translation search "mercy" --language nya
```

Search imported Arabic verse text:

```bash
python -m quran_cli search "الحمد"
```

### Import Quran text

Download the Uthmani edition in **Text (with aya numbers)** format from
[Tanzil's official download page](https://tanzil.net/download/), then import
the unchanged UTF-8 file:

```bash
python -m quran_cli.import_tanzil path/to/tanzil-uthmani.txt --confirm-uthmani
```

The importer validates the expected 114 Surahs and 6,236 Ayahs and records
source and license information in SQLite. Read [the Tanzil import guide](docs/tanzil-import.md)
and [Tanzil's text license](https://tanzil.net/docs/text_license) before
redistribution.

The generic JSON importer is also available for other verified editions:

```bash
python -m quran_cli.import_arabic path/to/arabic-quran.json
```

It requires source, edition, license and attribution metadata and refuses to
mix or overwrite an existing Arabic dataset.

### Import a translation

Prepare a UTF-8 JSON file using the documented translation format, then run:

```bash
python -m quran_cli.import_translation path/to/translation.json
```

The importer validates verse references, rejects duplicate entries and
preserves source and attribution metadata. Partial translations are supported.

### Import and read Hadith

Obtain the HadeethEnc English SQLite dataset from
[HadeethEnc](https://hadeethenc.com/en/browse/download/en/sqlite), then import
it into the local database:

```bash
python -m quran_cli.import_hadeethenc --source path/to/hadeethenc-en.sqlite
```

List imported collections and read a Hadith by its source reference:

```bash
python -m quran_cli hadith list
python -m quran_cli hadith read 1
```

The importer preserves the source content and attribution. Review the
applicable HadeethEnc terms before redistributing any dataset.

## Controls

- ↑ / ↓ → Navigate tracks
- ENTER → Play selected track
- SPACE → Pause / Resume
- n → Next track
- q → Quit

## Dependencies

- Python 3
- `mpv` for audio playback

## Roadmap

- [x] SQLite schema foundation and source metadata
- [x] Translation JSON import format and validation
- [x] Quran reader: verse reading, Surah reading and Surah catalogue
- [x] Arabic verse search using SQLite FTS5
- [x] Strict Arabic dataset importer and provenance storage
- [x] Tanzil Uthmani text-file importer and license provenance
- [ ] Import a Tanzil source file and independently verify the resulting database
- [x] QuranEnc Chichewa translation importer and 6,236-reference validation
- [x] Translation edition listing and translation-text search
- [x] HadeethEnc English SQLite importer with validation and category relationships
- [x] Hadith collection listing and Hadith reading by reference
- [ ] Hadith search and collection/language filters
- [ ] First-run guided download and database setup
- [ ] Explicit audio-to-Surah mapping and playback integration
- [ ] Translation edition selection when multiple translators are installed
- [ ] Additional translations and Tafsir
- [ ] Offline dataset packaging, update workflow and integrity checks

## Data integrity and licensing

Religious text must come from verifiable sources. Every imported translation
must retain its source and attribution details. Confirm redistribution rights
before bundling datasets or audio in releases. Missing Surahs or Ayahs remain
marked unavailable; they are never filled with guessed content.

## Contributing

Contributions are welcome, especially verified datasets with clear source,
edition, license and attribution information; tests; Linux/Termux compatibility
improvements; and accessibility improvements.

## Acknowledgment

> “And whoever does good, it is for his own soul…”  
> — Qur’an 45:15

<p align="center">
<b>Built with intention. Designed for impact. 🕌</b>
</p>

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:14b8a6,100:0f766e&height=120&section=footer"/>
</p>
