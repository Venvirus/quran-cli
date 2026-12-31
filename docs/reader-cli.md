# Offline reader commands

The reader stores Quran text, translations and Hadith in a local SQLite database. The first run downloads and validates the supported datasets. Subsequent reading commands work from the local database without requiring a network connection.

## First run

Install the package from the repository:

\`\`\`bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
\`\`\`

Start the guided setup:

\`\`\`bash
quran-cli
\`\`\`

The setup downloads the Tanzil Uthmani Quran, the QuranEnc Chichewa translation and the HadeethEnc English dataset. It asks for confirmation that you have reviewed the applicable provider terms before downloading content. It validates the source data, imports it into the local database and checks SQLite integrity and record counts.

For an explicitly non-interactive setup after reviewing and accepting the provider terms:

\`\`\`bash
quran-cli setup --accept-content-terms
\`\`\`

## Reader commands

List all 114 Surahs:

\`\`\`bash
quran-cli ls
\`\`\`

Read one verse:

\`\`\`bash
quran-cli read 1:1
\`\`\`

Read one verse with the Chichewa translation:

\`\`\`bash
quran-cli read 1:1 --language nya
\`\`\`

Read an entire Surah:

\`\`\`bash
quran-cli s 1
\`\`\`

Search imported Arabic text using SQLite FTS5 syntax:

\`\`\`bash
quran-cli search "الحمد"
quran-cli search "الله" --limit 10
\`\`\`

List imported translation editions and search their text:

\`\`\`bash
quran-cli tl
quran-cli ts "love"
quran-cli ts "mercy" --language nya --limit 10
\`\`\`

List Hadith collections and read a Hadith:

\`\`\`bash
quran-cli hadith list
quran-cli hadith read 1751
\`\`\`

Use a non-default database by placing the global option before the command:

\`\`\`bash
quran-cli --database /path/to/quran.db ls
\`\`\`

## Important behavior

- The reader does not fabricate Quran text or translation content.
- Downloaded datasets are stored locally and are not bundled in the Git repository.
- Existing complete datasets are not downloaded again during setup.
- Incomplete or inconsistent Quran and translation datasets are rejected rather than silently overwritten or mixed with another edition.
- Translation display requires the relevant edition to be imported; the default setup includes Chichewa (nya).
- Arabic search uses SQLite FTS5. Translation search uses literal substring matching and can be filtered by language.
- Source attribution and content license metadata are retained in the database. Keep the applicable notices with any redistribution permitted by the providers.
