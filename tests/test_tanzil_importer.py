from pathlib import Path

import pytest

from quran_cli.database import ValidationError
from quran_cli.import_arabic import EXPECTED_AYAH_COUNTS, validate_arabic_dataset
from quran_cli.import_tanzil import (
    TANZIL_ATTRIBUTION,
    load_tanzil_txt,
    main,
)


def test_load_tanzil_txt_preserves_verse_text_and_license_metadata(tmp_path):
    path = tmp_path / "tanzil.txt"
    rows = ["# Tanzil copyright notice", "# Keep this notice with redistributed copies"]
    for surah, count in enumerate(EXPECTED_AYAH_COUNTS, start=1):
        for ayah in range(1, count + 1):
            text = f" آية {ayah} من السورة {surah} "
            rows.append(f"{surah}|{ayah}|{text}")
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")

    payload = load_tanzil_txt(path)
    verses = validate_arabic_dataset(payload)

    assert len(verses) == 6236
    assert verses[0]["arabic_text"] == " آية 1 من السورة 1 "
    assert payload["metadata"]["source_name"] == "Tanzil Project"
    assert payload["metadata"]["dataset_key"] == "tanzil-uthmani-v1.1"
    assert payload["metadata"]["attribution"] == TANZIL_ATTRIBUTION
    assert "CHANGING IT IS NOT ALLOWED" in payload["metadata"]["attribution"]


def test_load_tanzil_txt_rejects_non_data_non_comment_line(tmp_path):
    path = tmp_path / "bad-tanzil.txt"
    path.write_text("This is not a Tanzil data row\n", encoding="utf-8")
    with pytest.raises(ValidationError, match="Invalid Tanzil row"):
        load_tanzil_txt(path)


def test_load_tanzil_txt_rejects_invalid_number_fields(tmp_path):
    path = tmp_path / "bad-number.txt"
    path.write_text("x|1|نص عربي\n", encoding="utf-8")
    with pytest.raises(ValidationError, match="Invalid Surah/Ayah"):
        load_tanzil_txt(path)


def test_load_tanzil_txt_accepts_utf8_bom_and_crlf(tmp_path):
    path = tmp_path / "bom.txt"
    path.write_bytes("\ufeff1|1|بِسْمِ اللَّهِ\r\n".encode("utf-8"))
    payload = load_tanzil_txt(path)
    assert payload["verses"][0]["arabic_text"] == "بِسْمِ اللَّهِ"


def test_tanzil_cli_requires_explicit_uthmani_confirmation():
    with pytest.raises(SystemExit) as exc:
        main(["does-not-need-to-exist.txt"])
    assert exc.value.code == 2
