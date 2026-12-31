# Chichewa audio source and coverage

## Primary source

The Chichewa Surah MP3 catalogue is sourced from [TrueMuslims: MP3 Quran in Chichewa](https://truemuslims.net/Chichewa.html).

The page publishes these download URLs:

`https://www.truemuslims.net/Quran/Chichewa/{surah-number-padded-to-3-digits}.mp3`

The repository's existing `quran.json` entries already use this URL pattern and point to the same TrueMuslims host and path. The catalogue is therefore retained as the primary source mapping; it is not necessary to replace or rewrite its entries.

## Verified catalogue coverage

The source page lists 72 Surahs, not all 114:

- Surahs 1 through 57
- Surahs 100 through 114

Surahs 58 through 99 are not listed on this page. The CLI must report those recordings as unavailable rather than infer URLs or claim complete coverage.

The JSON `id` is a catalogue identifier. It is not a Surah number. The application resolves a recording using its `title` field (for example, `Surah 100`), preserving the original IDs for compatibility.

## Preservation and future expansion

- Keep the existing `quran.json` catalogue and any locally downloaded MP3 files intact.
- Do not delete, rename, or overwrite local recordings as part of source migration.
- Do not generate entries for missing Surahs from the URL pattern alone. A predictable URL is not proof that a recording exists or is the correct Chichewa recording.
- Before adding a new recording, verify that the source serves a valid audio file, that its content is the intended Surah in Chichewa, and that redistribution or local caching is permitted by the source's terms.
- Keep source attribution visible in project documentation.

The source page provides download links. This documentation does not claim that all 72 MP3 files have been independently downloaded, decoded, or audio-verified.
