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

The existing player includes a collection of 72 Chichewa audio entries. This
is a partial audio collection, not a complete Quran text dataset. Audio track
IDs are not Quran Surah numbers; use the explicit Surah mapping in the source
metadata.

The offline SQLite foundation, translation JSON importer and initial reader CLI
are being developed on the `feature/offline-quran-database` branch. The original
player remains available while the new data layer is built.

## Current player features

- Chichewa audio collection (72 entries)
- Autoplay next track
- Pause and resume playback
- Terminal interface
- Audio playback using `mpv`
- Linux and Termux support

## Offline data architecture

- **Arabic Quran text:** separate canonical verse records, to be populated from
  a complete, verified source.
- **Translations:** separate verse-level records with language, translator,
  source, license and attribution metadata.
- **Tafsir and Hadith:** separate data models; no invented text or grading.
- **Audio:** media files and metadata remain separate from Quran text.
- **Storage:** local SQLite database; no hosted database service is required.

See [database architecture](docs/database.md),
[Tanzil import guide](docs/tanzil-import.md),
[Arabic dataset import format](docs/arabic-import.md),
[translation import format](docs/translation-import.md), and
[reader CLI guide](docs/reader-cli.md).

### First reader commands

Initialize the database and list the 114 Surah slots:

```bash
python -m quran_cli init
python -m quran_cli surah list
```

Read an imported verse or Surah:

```bash
python -m quran_cli read 1:1
python -m quran_cli surah read 1
```

Display a translation that has been imported into the database:

```bash
python -m quran_cli read 1:1 --language nya
```

List available translation editions and search their text:

```bash
python -m quran_cli translation list
python -m quran_cli translation search "mercy" --language nya
```

Search imported Arabic verse text:

```bash
python -m quran_cli search "الحمد"
```

These commands show only imported content. A newly initialized database
contains Surah slots but no Quran verse text.

### Import the Tanzil Uthmani Arabic text

Download the **Uthmani** edition in **Text (with aya numbers)** format from
[Tanzil's official download page](https://tanzil.net/download/), then import
that unchanged UTF-8 file:

```bash
python -m quran_cli.import_tanzil path/to/tanzil-uthmani.txt --confirm-uthmani
```

The importer validates all 114 Surahs and 6,236 Ayahs, preserves the source
verse text, and stores Tanzil's full attribution and license notice in SQLite.
Read [the Tanzil import guide](docs/tanzil-import.md) and [Tanzil's text
license](https://tanzil.net/docs/text_license) before redistribution.

The generic JSON importer remains available for other verified editions:

```bash
python -m quran_cli.import_arabic path/to/arabic-quran.json
```

It requires source, edition, license and attribution metadata and refuses to
mix or overwrite an existing Arabic dataset. See [Arabic import format](docs/arabic-import.md).

### Import a translation

After importing and verifying the Arabic verse dataset, prepare a UTF-8 JSON
file using the documented `quran-cli.translation` format, then run:

```bash
python -m quran_cli.import_translation path/to/translation.json
```

The importer checks verse references, rejects duplicate entries and preserves
source/attribution metadata. It does not scrape, translate, or silently invent
missing verses. Partial translations are supported.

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

- [x] SQLite schema foundation
- [x] Translation JSON import format and validation
- [x] Initial read, Surah-list and Arabic-search CLI commands
- [x] Strict complete Arabic dataset importer and provenance storage
- [x] Tanzil Uthmani text-file importer and license provenance
- [ ] Import a Tanzil source file and independently verify the resulting database
- [x] QuranEnc Chichewa translation importer and 6,236-reference validation
- [ ] Explicit audio-to-Surah mapping and playback integration
- [x] Translation edition listing and text search
- [ ] Translation edition selection when multiple translators are installed
- [ ] Additional translations and Tafsir
- [ ] Hadith collections and search
- [ ] Offline dataset packaging and integrity checks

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
