<div align="center">

  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:071b2d,45:075985,100:0d9488&height=210&section=header&text=Quran%20CLI&fontSize=58&fontColor=ffffff&fontAlignY=38&desc=Read%20%7C%20Listen%20%7C%20Explore&descAlignY=61&descSize=19" width="100%" alt="Quran CLI banner" />

  <h3>A focused Quran and Hadith experience, built for your terminal.</h3>
  <p>Read verses, explore translations, search transliteration, browse Hadith and listen to recitations without leaving the command line.</p>

  <p>
    <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" />
    <img src="https://img.shields.io/badge/Storage-SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite" />
    <img src="https://img.shields.io/badge/Interface-Terminal-0F766E?style=for-the-badge&logo=windowsterminal&logoColor=white" alt="Terminal interface" />
    <img src="https://img.shields.io/badge/License-All%20rights%20reserved-7C3AED?style=for-the-badge" alt="All rights reserved" />
  </p>

  <p>
    <a href="#-overview">Overview</a> ·
    <a href="#-features">Features</a> ·
    <a href="#-installation">Install</a> ·
    <a href="#-commands">Commands</a> ·
    <a href="#-audio">Audio</a> ·
    <a href="#-data-and-sources">Data and sources</a>
  </p>

</div>

---

## 🕌 Overview

**Quran CLI** is an offline-first command-line application for reading and exploring Quran content. It combines a local SQLite data layer with terminal commands and interactive interfaces.

The project is designed around a simple principle: religious text and media must be traceable to their sources. Imported content retains source and attribution metadata, and missing material is reported rather than invented.

| Area | What is included |
| --- | --- |
| Quran reader | Surah catalogue, verse reading and imported Arabic Quran text |
| Transliteration | Quran Foundation transliteration sync, verse display and indexed Latin-letter search |
| Translations | Translation import, edition listing, Chichewa display and translation search |
| Hadith | HadeethEnc SQLite import, collection listing and reference lookup |
| Audio | Chichewa recordings, EveryAyah reciters and Quran Foundation audio integration |
| Terminal interfaces | Interactive reader and visual audio player |

> [!NOTE]
> **Development status:** This repository is under active development on the `feature/v1.1.0-transliteration-search` branch. The current feature work includes the SQLite-backed Quran reader, translation and Hadith import workflows, Quran Foundation transliteration sync and indexed search, and audio playback through Chichewa, EveryAyah and Quran Foundation, including an interactive terminal audio player. These changes are still under development and should not be assumed to be part of the published `v1.0.0` release. Quran text, translation and Hadith content databases are obtained or imported separately and are not committed to this repository. The existing Chichewa audio catalogue is included; the MP3 recordings themselves are hosted externally and are not bundled.

## ✨ Features

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>📖 Quran reading</h3>
      <ul>
        <li>114-Surah catalogue</li>
        <li>Read a verse or an imported Surah</li>
        <li>Arabic text and translation data stored in SQLite</li>
        <li>Interactive terminal reader</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>🔎 Transliteration search</h3>
      <ul>
        <li>Quran Foundation transliteration data</li>
        <li>SQLite FTS5 indexed search</li>
        <li>Latin-letter queries such as <code>Allah</code> and <code>Ar-Rahman</code></li>
        <li>Read cached transliteration by verse reference</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🌍 Translation library</h3>
      <ul>
        <li>Structured JSON import and validation</li>
        <li>Language and translator metadata</li>
        <li>Read translations alongside transliteration</li>
        <li>Search imported translation text</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>📚 Hadith library</h3>
      <ul>
        <li>HadeethEnc English SQLite importer</li>
        <li>Collection and category validation</li>
        <li>Read Hadith by reference</li>
        <li>Preserve grading, explanation and attribution fields</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🎧 Audio playback</h3>
      <ul>
        <li>72-entry Chichewa Surah catalogue</li>
        <li>EveryAyah recitation provider</li>
        <li>Quran Foundation audio API integration</li>
        <li>Play, pause, resume and stop with <code>mpv</code></li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>🖥️ Terminal experience</h3>
      <ul>
        <li>Interactive Quran reader</li>
        <li>Scrollable audio library</li>
        <li>Playback progress, status and volume controls</li>
        <li>Linux and WSL-friendly runtime handling</li>
      </ul>
    </td>
  </tr>
</table>

## 🚀 Installation

### Requirements

- Python **3.10 or newer**
- Linux, WSL2 or another supported terminal environment
- `mpv` for audio playback
- Internet connection for first-run content setup and online providers

### 1. Install system audio support

On Kali Linux or Debian-based distributions:

```bash
sudo apt update
sudo apt install mpv
```

For WSL2, make sure WSLg audio is available and working before testing playback.

### 2. Clone the repository

```bash
git clone https://github.com/Venvirus/quran-cli.git
cd quran-cli
```

### 3. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 4. Install Quran CLI

```bash
python -m pip install --upgrade pip
python -m pip install -e .
```

### 5. Start the application

```bash
quran-cli
```

On first run, the guided setup downloads and validates the supported Quran, Chichewa translation and English Hadith datasets. Review the displayed source information and applicable provider terms before accepting the setup. Data is stored in your user data directory and can then be used locally.

Run setup again explicitly with:

```bash
quran-cli setup
```

If you have already reviewed and accepted the applicable provider terms, setup can be confirmed non-interactively:

```bash
quran-cli setup --accept-content-terms
```

## 🧭 Commands

### Quran reader

| Task | Command |
| --- | --- |
| Open interactive reader | `quran-cli ui` |
| List all Surahs | `quran-cli ls` |
| Read a Surah | `quran-cli s 1` |
| Read one verse | `quran-cli read 1:1` |
| Read using another imported translation | `quran-cli read 1:1 --language <code>` |

The reader displays the available transliteration and translation layers. The default translation is Chichewa when that edition is installed. Arabic-script display depends on the imported Quran text and reader functionality available in the installed version.

### Transliteration

Synchronize transliteration data from Quran Foundation:

```bash
quran-cli sync
```

Read a cached verse:

```bash
quran-cli transliteration read 1:1
```

Search indexed transliteration:

```bash
quran-cli search "Allah"
quran-cli search "Ar-Rahman"
```

The search index is built from cached Quran Foundation transliteration. Run sync before searching if no transliteration data has been cached.

### Translations

```bash
# List imported translation editions
quran-cli tl

# Search translation text
quran-cli ts "mercy"
quran-cli ts "mtendere" --language nya
```

### Hadith

```bash
# List imported collections
quran-cli hadith list

# Read a Hadith by reference
quran-cli hadith read 1
```

### Database location

By default, the database is stored under:

```text
~/.local/share/quran-cli/quran.db
```

Set a custom path with the environment variable:

```bash
export QURAN_CLI_DATABASE="$HOME/quran-data/quran.db"
```

Or pass the global option before the command:

```bash
quran-cli --database /path/to/quran.db ls
```

## 🎧 Audio

Quran CLI supports three audio sources.

| Provider | Coverage and use |
| --- | --- |
| Chichewa catalogue | Existing full-Surah recordings, currently 72 entries |
| EveryAyah | Ayah-by-Ayah recitation files from supported reciters |
| Quran Foundation | Recitation catalogue and audio API, with API credentials |

### Browse available providers and reciters

```bash
quran-cli audio reciters
quran-cli audio reciters --provider chichewa
quran-cli audio reciters --provider everyayah
quran-cli audio reciters --provider qf
```

### Play audio

Play a Chichewa full-Surah recording:

```bash
quran-cli audio play 1
quran-cli audio play 100
```

Play a full Surah or individual Ayah from EveryAyah:

```bash
quran-cli audio play 1 --provider everyayah --reciter alafasy
quran-cli audio play 2:255 --provider everyayah --reciter husary
```

Play using a Quran Foundation recitation ID:

```bash
quran-cli audio play 2:255 --provider qf --reciter 7
```

Quran Foundation audio requires an API application authorized for the `content.audio.read` scope. Configure credentials locally as environment variables:

```bash
export QF_CLIENT_ID="your-client-id"
export QF_CLIENT_SECRET="your-client-secret"
```

Do not commit credentials or share them in issue reports.

### Visual terminal audio player

Launch the interactive player:

```bash
quran-cli audio ui
```

The `audio player` command is an alias.

| Key | Action |
| --- | --- |
| ↑ / ↓ or `j` / `k` | Select a track |
| `Enter` | Play selected track |
| `Space` | Pause or resume |
| `n` / `p` or ← / → | Next or previous |
| `+` / `-` | Increase or decrease volume |
| `s` | Stop playback |
| `q` / `Esc` | Exit the player and stop playback |

The player currently browses the Chichewa catalogue. EveryAyah and Quran Foundation playback are available through the command-line interface. Its animated bars are a visual activity effect, not a waveform measured from the audio signal.

### Playback controls

```bash
quran-cli audio pause
quran-cli audio resume
quran-cli audio stop
```

### Chichewa catalogue coverage

The Chichewa catalogue uses [TrueMuslims: MP3 Quran in Chichewa](https://truemuslims.net/Chichewa.html) as its primary source. The source page lists **72 Surahs**:

- Surahs 1 through 57
- Surahs 100 through 114

Surahs 58 through 99 are not listed by this source. The project preserves the existing catalogue IDs and resolves tracks by their Surah titles. It does not infer missing recordings from predictable URLs.

See [Chichewa audio source and coverage](docs/chichewa-audio.md) for verification and preservation notes.

## 📦 Data and sources

Quran and Hadith datasets are handled separately from the application code. They are stored locally and are not bundled in this Git repository.

| Content | Source / workflow |
| --- | --- |
| Quran text | QuranEnc first-run dataset; optional verified Tanzil Uthmani import |
| Transliteration | Quran Foundation API |
| Chichewa translation | QuranEnc |
| English Hadith | HadeethEnc SQLite dataset |
| Chichewa audio | TrueMuslims source catalogue |
| Additional recitations | EveryAyah and Quran Foundation |

### Import a Tanzil Uthmani text file

Download the Uthmani edition in **Text (with aya numbers)** format from [Tanzil](https://tanzil.net/download/), then import the unchanged UTF-8 file:

```bash
python -m quran_cli.import_tanzil path/to/tanzil-uthmani.txt --confirm-uthmani
```

The importer validates the expected 114 Surahs and 6,236 Ayahs. Review the [Tanzil text license](https://tanzil.net/docs/text_license) and the [import guide](docs/tanzil-import.md) before redistributing the dataset.

### Import a translation

Prepare a UTF-8 JSON file using the documented format:

```bash
python -m quran_cli.import_translation path/to/translation.json
```

### Import HadeethEnc SQLite data

Obtain the English SQLite dataset from [HadeethEnc](https://hadeethenc.com/en/browse/download/en/sqlite), then import it:

```bash
python -m quran_cli.import_hadeethenc --source path/to/hadeethenc-en.sqlite
```

### Documentation

- [Database architecture](docs/database.md)
- [Reader CLI guide](docs/reader-cli.md)
- [Arabic dataset format](docs/arabic-import.md)
- [Translation dataset format](docs/translation-import.md)
- [Tanzil import guide](docs/tanzil-import.md)
- [Chichewa audio source and coverage](docs/chichewa-audio.md)

## 🛡️ Data integrity and licensing

Accuracy, provenance and source permissions matter.

- Preserve source text and required attribution.
- Review each provider's terms before downloading, caching or redistributing content.
- Do not assume a software license grants rights to Quran text, translations, Hadith datasets or audio.
- Do not commit downloaded datasets or API credentials.
- Do not fabricate missing Surahs, Ayahs, translations or recordings.
- The repository currently has no general open-source software license. All rights to the project code are reserved.

## 🗺️ Roadmap

- [x] SQLite data layer and source metadata
- [x] Quran reader and Surah catalogue
- [x] Translation import and search
- [x] Quran Foundation transliteration sync and indexed search
- [x] HadeethEnc import and Hadith reading
- [x] Chichewa and EveryAyah audio playback
- [x] Quran Foundation audio integration
- [x] Interactive terminal reader
- [x] Visual terminal audio player
- [ ] Audio-to-Surah mapping and reader/player integration
- [ ] Hadith search and collection/language filters
- [ ] Multiple translation edition selection
- [ ] Additional verified translations and Tafsir
- [ ] Offline dataset packaging, updates and integrity checks

## 🤝 Contributing

Bug reports, documentation improvements, test coverage and verified dataset integrations are welcome.

When opening an issue or pull request, include:

1. A clear description of the problem or proposed change.
2. Reproduction steps and expected behavior.
3. Relevant test output and environment details.
4. Source, edition, license and attribution information for any dataset contribution.

Please do not include API secrets, personal data or copyrighted datasets without permission.

---

<div align="center">

  **Read with care. Build with integrity.**

  <sub>Quran CLI · Terminal-first Quran and Hadith tools</sub>

  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:0d9488,55:075985,100:071b2d&height=110&section=footer" width="100%" alt="" />

</div>
