import pytest

from quran_cli import import_quranenc_chichewa as quranenc
from quran_cli.database import ValidationError


def test_fetch_metadata_returns_provider_version(monkeypatch):
    monkeypatch.setattr(
        quranenc,
        "_request_json",
        lambda url, timeout: {
            "translations": [{
                "key": "chichewa_betala",
                "version": "V1.0.0",
                "last_update": 1649030400,
                "title": "Chichewa Translation",
            }]
        },
    )

    metadata = quranenc.fetch_metadata()

    assert metadata["version"] == "V1.0.0"
    assert metadata["last_update"] == 1649030400


def test_fetch_metadata_rejects_missing_provider_version(monkeypatch):
    monkeypatch.setattr(
        quranenc,
        "_request_json",
        lambda url, timeout: {"translations": []},
    )

    with pytest.raises(ValidationError, match="version metadata"):
        quranenc.fetch_metadata()
