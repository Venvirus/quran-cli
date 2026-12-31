<div align="center">

  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:064e3b,45:0f766e,100:14b8a6&height=190&section=header&text=Quran%20CLI&fontSize=52&fontColor=ffffff&fontAlignY=38&desc=Read.%20Learn.%20Stay%20Connected.&descAlignY=60&descSize=18" width="100%" alt="Quran CLI banner" />

  <p><strong>Quran reading, translations, Hadith and audio, brought together in your terminal.</strong></p>

  <p>
    <img src="https://img.shields.io/badge/Version-1.0.0-0f766e?style=flat-square" alt="Version 1.0.0" />
    <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10 and newer" />
    <img src="https://img.shields.io/badge/Database-SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white" alt="SQLite" />
    <img src="https://img.shields.io/badge/Platform-Linux%20%7C%20Termux-2ea44f?style=flat-square" alt="Linux and Termux" />
    <img src="https://img.shields.io/badge/Status-Active%20Development-e0a12d?style=flat-square" alt="Active development" />
  </p>

  <p>
    <a href="#-overview">Overview</a> ·
    <a href="#-features">Features</a> ·
    <a href="#-quick-start">Quick start</a> ·
    <a href="#-data-import">Data import</a> ·
    <a href="#-roadmap">Roadmap</a> ·
    <a href="#-contributing">Contributing</a>
  </p>

</div>

---

## 🕌 Overview

**Quran CLI** is an offline-first command-line project bringing Quran reading, translations, Hadith content and audio playback into a lightweight terminal workflow.

The repository contains two complementary components:

| Component | What it provides |
| --- | --- |
| **Original audio player** | A 72-entry Chichewa audio collection, playback controls, autoplay and `mpv` integration. |
| **Offline reader** | A SQLite-backed data layer, Surah and verse reading, translation display and Hadith collection browsing. |

> [!IMPORTANT]
> This project is under active development. On first run, the CLI downloads and validates the supported Quran, translation and Hadith datasets into a local SQLite database. Quran and Hadith content databases are **not** committed to this repository.

## ✨ Features

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>📖 Quran reader</h3>
      <ul>
        <li>114-Surah catalogue with Arabic and English names</li>
        <li>Read individual verses or an entire imported Surah</li>
        <li>Arabic and Latin-letter transliteration search with SQLite FTS5</li>
        <li>Imported-verse counts and availability checks</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>🌍 Translations</h3>
      <ul>
        <li>Structured translation importer</li>
        <li>Language and translator metadata</li>
        <li>Display translations beside Arabic text</li>
        <li>List editions and search translation text</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>📚 Hadith</h3>
      <ul>
        <li>HadeethEnc English SQLite importer</li>
        <li>Validation of records and category relationships</li>
        <li>Arabic text, grading and explanations</li>
        <li>List collections and read by reference</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>🎧 Audio player</h3>
      <ul>
        <li>72 Chichewa audio entries</li>
        <li>Autoplay next track</li>
        <li>Pause and resume playback</li>
        <li>Terminal controls with <code>mpv</code></li>
      </ul>
    </td>
  </tr>
</table>

### Built around local data

- **SQLite storage:** no hosted database service is required.
- **Source provenance:** imported datasets retain source and attribution metadata.
- **Separate content models:** Quran text, translations, Hadith and audio are stored independently.
- **No fabricated text:** the reader displays imported content and reports missing content as unavailable.

The original audio player remains separate from the new Quran text database. Automatic audio-to-Surah integration is still planned. Tafsir support is also planned; no Tafsir dataset or reader is currently included.

## 🚀 Quick start

### Requirements

- Python 3
- `mpv` for audio playback

Clone the repository and enter the project directory:

```bash
git clone https://github.com/Venvirus/quran-cli.git
cd quran-cli
```

Create and activate a virtual environment (recommended):

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install the CLI into the virtual environment:

```bash
python -m pip install -e .
```

Start the reader and complete the guided first-run setup:

```bash
quran-cli
```

The first run downloads and validates the Uthmanic Hafs v20 Arabic Quran text from QuranEnc, the Chichewa translation from QuranEnc, and the English Hadith dataset from HadeethEnc. It imports the permitted Quran text and does not install or redistribute the bundled King Fahd Complex fonts. Existing databases retain their original Arabic edition. You will be shown the content providers and asked to confirm that you have reviewed their applicable terms before any content is downloaded. The datasets are stored in your user data directory and are available offline after setup.

To run setup explicitly later:

```bash
quran-cli setup
```

If you have already reviewed and accepted the applicable provider terms, you can confirm non-interactively:

```bash
quran-cli setup --accept-content-terms
```

List the Surahs:

```bash
quran-cli ls
```

Launch the interactive terminal interface:

```bash
quran-cli ui
```

Use the arrow keys or `j`/`k` to navigate menus, `Enter` to select, `n`/`p` (or left/right arrows) to move between Ayahs, and `b` to go back. Existing CLI commands remain available.

> [!NOTE]
> Internet access is required for the initial content download. Once setup completes, Quran reading, translation lookup and Hadith reading use the local database. Content datasets are not bundled in the Git repository.

## 🧭 Reader commands

| Task | Command |
| --- | --- |
| List Surahs | `quran-cli ls` |
| Read a verse with transliteration and Chichewa | `quran-cli read 1:1` |
| Read a Surah with transliteration and Chichewa | `quran-cli s 1` |
| Select another imported translation (default is Chichewa) | `quran-cli read 1:1 --language <code>` |
| List translations | `quran-cli tl` |
| Search translation text | `quran-cli ts "mercy" --language nya` |
| Search Arabic text | `quran-cli search "الحمد"` |
| Search using Latin transliteration | `quran-cli search "Allah"` or `quran-cli search "Ar-Rahman"` |
| List Hadith collections | `quran-cli hadith list` |
| Read Hadith reference 1 | `quran-cli hadith read 1` |

Use a custom database path by placing the global option before the command:

```bash
python -m quran_cli --database /path/to/quran.db surah list
```

More detail: [Reader CLI guide](docs/reader-cli.md).

The reader displays two text layers by default: Quran Foundation Latin transliteration and the QuranEnc Chichewa translation. It does not display Arabic script. The Chichewa edition attribution and Quran Foundation transliteration attribution are printed once per reading command.

## 📦 Data import

Quran and Hadith content files are obtained separately and stored locally. They are intentionally not bundled in Git.

### Arabic Quran text | Tanzil

Download the **Uthmani** edition in **Text (with aya numbers)** format from [Tanzil](https://tanzil.net/download/), then import the unchanged UTF-8 file:

```bash
python -m quran_cli.import_tanzil path/to/tanzil-uthmani.txt --confirm-uthmani
```

The importer validates the expected 114 Surahs and 6,236 Ayahs and records source and license information in SQLite. Review the [Tanzil import guide](docs/tanzil-import.md) and [Tanzil text license](https://tanzil.net/docs/text_license) before redistribution.

A generic JSON importer is also available for other verified editions:

```bash
python -m quran_cli.import_arabic path/to/arabic-quran.json
```

### Translations

Prepare a UTF-8 JSON file using the documented translation format:

```bash
python -m quran_cli.import_translation path/to/translation.json
```

The importer validates verse references, rejects duplicate entries and preserves source and attribution metadata. Partial translations are supported. The repository includes the QuranEnc Chichewa importer workflow; translation content itself is not committed.

### Hadith | HadeethEnc

Obtain the English SQLite dataset from [HadeethEnc](https://hadeethenc.com/en/browse/download/en/sqlite), then import it:

```bash
python -m quran_cli.import_hadeethenc --source path/to/hadeethenc-en.sqlite
```

Read imported content with:

```bash
python -m quran_cli hadith list
python -m quran_cli hadith read 1
```

The importer validates source records and category relationships and preserves source content and attribution. Review the applicable HadeethEnc terms before redistributing datasets.

### Documentation

- [Database architecture](docs/database.md)
- [Tanzil import guide](docs/tanzil-import.md)
- [Arabic dataset format](docs/arabic-import.md)
- [Translation dataset format](docs/translation-import.md)
- [Reader CLI guide](docs/reader-cli.md)

## 🎧 Audio commands

The default Chichewa audio catalogue in `quran.json` uses the TrueMuslims [Chichewa Quran MP3 collection](https://truemuslims.net/Chichewa.html) as its primary source. The page and catalogue cover 72 Surahs only: 1-57 and 100-114. Surahs 58-99 are not listed. Existing catalogue IDs, titles, URLs and local audio files are preserved; IDs are not assumed to equal Surah numbers. The CLI also supports EveryAyah recitation audio as a separate provider. See the [Chichewa audio source and coverage notes](docs/chichewa-audio.md).

List available audio:
```bash
quran-cli audio reciters
quran-cli audio reciters --provider chichewa
quran-cli audio reciters --provider everyayah
```

Play a complete Chichewa Surah (only Surahs present in the existing 72-entry catalogue are available):
```bash
quran-cli audio play 1
quran-cli audio play 100
```

Play Quran recitation from EveryAyah, either a complete Surah or one Ayah:
```bash
quran-cli audio play 1 --provider everyayah --reciter alafasy
quran-cli audio play 2:255 --provider everyayah --reciter husary
```

Launch the visual terminal audio player:
```bash
quran-cli audio ui
# alias: quran-cli audio player
```

The player provides a scrollable Chichewa track library, animated audio activity bars, playback status and progress, volume adjustment, and keyboard controls. Use the arrow keys to select tracks, `Enter` to play, `Space` to pause/resume, `n`/`p` for next/previous, `+`/`-` to adjust volume, `s` to stop and `q` to quit. The visual bars are an activity animation, not a measured audio waveform. The visual player currently browses the Chichewa catalogue; EveryAyah and Quran Foundation remain available through the existing `audio play` commands.

Playback controls:
```bash
quran-cli audio pause
quran-cli audio resume
quran-cli audio stop
```

Audio playback requires `mpv`. The CLI runs it in the background and communicates through a local Unix socket. EveryAyah and Quran Foundation build temporary playlists for complete-Surah playback. Quran Foundation requires `QF_CLIENT_ID` and `QF_CLIENT_SECRET` environment variables and an API application authorized for the separate `content.audio.read` scope. Its numeric recitation IDs come from the Quran Foundation catalogue and are not chapter-reciter IDs. Chichewa audio remains separate and unchanged. Set `QURAN_CLI_AUDIO_CATALOG` if your `quran.json` catalogue is stored outside the project or standard install locations.

## 🎮 Original audio player

The original player remains available and retains its existing controls. Its Chichewa source is the TrueMuslims collection, which currently lists 72 recordings (Surahs 1-57 and 100-114), not the complete 114-Surah Quran. See [source and coverage details](docs/chichewa-audio.md).

| Key | Action |
| --- | --- |
| ↑ / ↓ | Navigate tracks |
| ENTER | Play selected track |
| SPACE | Pause / resume |
| `n` | Next track |
| `q` | Quit |

Audio playback uses `mpv`. The 72 audio entries are a partial collection, and audio track IDs must not be treated as Quran Surah numbers.

## 🗺️ Roadmap

- [x] SQLite schema foundation and source metadata
- [x] Translation JSON import format and validation
- [x] Quran verse reader, Surah reader and Surah catalogue
- [x] Arabic verse search using SQLite FTS5
- [x] Common Latin-letter transliteration search using Arabic FTS5
- [x] Strict Arabic dataset importer and provenance storage
- [x] Tanzil Uthmani text-file importer and license provenance
- [x] QuranEnc Chichewa importer and 6,236-reference validation
- [x] Translation edition listing and translation-text search
- [x] HadeethEnc English SQLite importer and category validation
- [x] Hadith collection listing and reading by reference
- [ ] Import a Tanzil source file and independently verify the resulting database
- [ ] Hadith search and collection/language filters
- [x] Guided first-run download and database setup
- [ ] Audio-to-Surah mapping and reader/player integration
- [ ] Translation edition selection when multiple translators are installed
- [ ] Additional translations and Tafsir
- [ ] Offline dataset packaging, updates and integrity checks

## 🔐 Data integrity and licensing

Religious text must come from verifiable sources. Preserve source text exactly as published and retain the required attribution and license information for each dataset.

- This repository currently has no general software license. All rights to the project code are reserved; no permission to reuse, modify or redistribute the code is granted by default.
- Do not assume that any future project code license would cover Quran, translation, Hadith or audio content.
- Confirm source-specific permissions before redistributing datasets.
- Keep downloaded content out of Git unless its redistribution terms explicitly permit it.
- Never fill missing Surahs or Ayahs with guessed content.

## 🤝 Contributing

Contributions are welcome, especially:

- Verified datasets with clear source, edition, license and attribution.
- Tests and database integrity improvements.
- Linux, WSL and Termux compatibility improvements.
- Reader usability and accessibility improvements.
- Documentation and bug reports.

Please include reproducible steps and relevant test results with bug reports or pull requests.

## 📜 Acknowledgment

> “And whoever does good, it is for his own soul…”  
> **Qur’an 45:15**

<div align="center">

  **Read with care. Built for everyday use. 🕌**

  <sub>Version 1.0.0 · Source available · All rights reserved · Offline-first</sub>

  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:14b8a6,55:0f766e,100:064e3b&height=110&section=footer" width="100%" alt="" />

</div>
