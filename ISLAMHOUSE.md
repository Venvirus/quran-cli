# QuranEnc integration

This module adds QuranEnc translations without changing the existing audio player,
its JSON audio catalogue, or the current terminal UI.

## Requirements

- Python 3.8+
- Internet access for the initial download and later updates
- No third-party Python packages

## First use

List available translations:

```sh
python quranenc.py list --language en
```

Download Al-Fatihah using the Rowwad English translation:

```sh
python quranenc.py sync english_rwwad --surah 1
```

Read it offline:

```sh
python quranenc.py read 1 --translation english_rwwad
```

Download all 114 surahs:

```sh
python quranenc.py sync english_rwwad --all
```

Inspect installed translations:

```sh
python quranenc.py installed
```

The default database is `~/quran-cli/quran.sqlite3`. Override it with
`--db /path/to/quran.sqlite3` (place the option before the subcommand).

## Content handling and attribution

- QuranEnc text is stored exactly as returned by the API. The application does
  not rewrite, normalize, strip, or paraphrase Arabic text, translations, or
  footnotes.
- Each displayed verse includes its QuranEnc source, translation title, and
  version.
- The SQLite database is local runtime data. Do not commit downloaded content
  or generated database files to this repository.
- Before each release, refresh the installed translations from the latest
  QuranEnc catalogue and API data, then test the displayed version and content.
- QuranEnc content remains subject to its own publication conditions and does
  not inherit the software licence.

Official API documentation: https://quranenc.com/en/home/api
Publication conditions: https://quranenc.com/en/home/about/publishing

## Audio

The existing Chichewa audio collection and mpv playback implementation remain
independent and unchanged. This module does not download, replace, or configure
audio.
