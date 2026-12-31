import csv
import io
import zipfile

import pytest

from quran_cli.database import ValidationError
from quran_cli.import_arabic import (
    EXPECTED_AYAH_COUNTS,
    EXPECTED_TOTAL_AYAHS,
)
from quran_cli.import_quranenc_hafs import (
    ATTRIBUTION,
    DATASET_KEY,
    EDITION,
    EXPECTED_FILES,
    LICENSE,
    SOURCE_NAME,
    SOURCE_URL,
    install_font_assets,
    parse_archive,
)


FAKE_TTF = b"\x00\x01\x00\x00synthetic-test-font"
FAKE_WOFF2 = b"wOF2synthetic-test-font"


def make_csv(*, mutate_first_row=None):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["id", "sura", "aya", "uthmani"])

    record_id = 0

    for surah, count in enumerate(EXPECTED_AYAH_COUNTS, start=1):
        for ayah in range(1, count + 1):
            record_id += 1
            row = [
                record_id,
                surah,
                ayah,
                f"آية اختبارية {surah}:{ayah}",
            ]

            if record_id == 1 and mutate_first_row is not None:
                row = mutate_first_row(row)

            writer.writerow(row)

    return output.getvalue().encode("utf-8")


def make_archive(
    *,
    csv_data=None,
    ttf=FAKE_TTF,
    woff2=FAKE_WOFF2,
    filenames=None,
):
    files = {
        "Quran_text.csv": csv_data if csv_data is not None else make_csv(),
        "Hafs_20.ttf": ttf,
        "Hafs_20.woff2": woff2,
    }

    if filenames is not None:
        files = {name: files[name] for name in filenames}

    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)

    return output.getvalue()


@pytest.fixture(scope="module")
def valid_archive():
    return make_archive()


def test_valid_archive_returns_complete_dataset_and_fonts(valid_archive):
    payload, fonts = parse_archive(valid_archive)

    assert payload["format"] == "quran-cli.arabic"
    assert payload["format_version"] == 1
    assert len(payload["verses"]) == EXPECTED_TOTAL_AYAHS == 6236

    assert payload["verses"][0]["surah_number"] == 1
    assert payload["verses"][0]["ayah_number"] == 1
    assert payload["verses"][-1]["surah_number"] == 114
    assert payload["verses"][-1]["ayah_number"] == 6

    metadata = payload["metadata"]
    assert metadata["dataset_key"] == DATASET_KEY
    assert metadata["edition"] == EDITION
    assert metadata["source_name"] == SOURCE_NAME
    assert metadata["source_url"] == SOURCE_URL
    assert metadata["license"] == LICENSE
    assert metadata["attribution"] == ATTRIBUTION
    assert metadata["text_type"] == "uthmani"

    assert set(fonts) == {"Hafs_20.ttf", "Hafs_20.woff2"}
    assert fonts["Hafs_20.ttf"] == FAKE_TTF
    assert fonts["Hafs_20.woff2"] == FAKE_WOFF2


def test_archive_missing_required_file_is_rejected():
    archive = make_archive(
        filenames=("Quran_text.csv", "Hafs_20.ttf")
    )

    with pytest.raises(ValidationError, match="Unexpected Hafs v20 archive contents"):
        parse_archive(archive)


def test_non_zip_archive_is_rejected():
    with pytest.raises(ValidationError, match="Cannot read QuranEnc Hafs"):
        parse_archive(b"this is not a ZIP archive")


def test_invalid_font_signature_is_rejected():
    archive = make_archive(ttf=b"NOT-A-VALID-FONT")

    with pytest.raises(ValidationError, match="invalid TrueType/OpenType signature"):
        parse_archive(archive)


def test_invalid_verse_coordinates_are_rejected():
    def change_first_coordinate(row):
        row[1] = 2
        return row

    archive = make_archive(
        csv_data=make_csv(mutate_first_row=change_first_coordinate)
    )

    with pytest.raises(ValidationError, match="coordinate mismatch"):
        parse_archive(archive)


def test_font_assets_are_installed_in_database_asset_directory(tmp_path):
    database = tmp_path / "data" / "quran.db"
    database.parent.mkdir()

    fonts = {
        "Hafs_20.ttf": FAKE_TTF,
        "Hafs_20.woff2": FAKE_WOFF2,
    }

    font_dir = install_font_assets(database, fonts)

    assert font_dir == database.parent / "quran-cli-assets" / "fonts"
    assert (font_dir / "Hafs_20.ttf").read_bytes() == FAKE_TTF
    assert (font_dir / "Hafs_20.woff2").read_bytes() == FAKE_WOFF2


def test_font_installation_rejects_missing_font(tmp_path):
    database = tmp_path / "quran.db"

    with pytest.raises(ValidationError, match="Missing font asset"):
        install_font_assets(
            database,
            {"Hafs_20.ttf": FAKE_TTF},
        )
