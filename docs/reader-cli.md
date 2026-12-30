# First reader commands

The first command-line reader is available on the development branch. It reads
only content already present in the local SQLite database.

## Commands

Initialize the database:

```bash
python -m quran_cli init
```

List all 114 Surah slots and show how many Ayahs have been imported:

```bash
python -m quran_cli surah list
```

Read one verse:

```bash
python -m quran_cli read 1:1
```

Read one verse with an imported translation:

```bash
python -m quran_cli read 1:1 --language nya
```

Read all imported verses in a Surah:

```bash
python -m quran_cli surah read 1
```

Search imported Arabic text using SQLite FTS5 syntax:

```bash
python -m quran_cli search "الحمد"
python -m quran_cli search "الله" --limit 10
```

Use a non-default database by placing the global option before the command:

```bash
python -m quran_cli --database /path/to/quran.db surah list
```

## Important behavior

- The reader does not download or fabricate Quran text.
- A newly initialized database contains 114 Surah metadata slots but no verse text.
- Reading a missing verse reports that it is unavailable.
- Translation display requires an imported translation and its language code.
- Search currently covers Arabic verse text only; translation search is a later task.
- Search uses FTS5 query syntax, so punctuation and operators may need quoting or simplification.
