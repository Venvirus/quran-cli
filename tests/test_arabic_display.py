import io

from quran_cli import cli


def test_arabic_is_omitted_when_explicitly_disabled(monkeypatch):
    monkeypatch.setenv("QURAN_CLI_ARABIC", "off")

    assert cli._format_arabic_text("بِسْمِ اللَّهِ") == "[Arabic omitted]"


def test_arabic_is_omitted_for_noninteractive_auto_output(monkeypatch):
    monkeypatch.setenv("QURAN_CLI_ARABIC", "auto")
    monkeypatch.setattr(cli.sys, "stdout", io.StringIO())

    assert cli._format_arabic_text("بِسْمِ اللَّهِ") == "[Arabic omitted]"


def test_arabic_is_shaped_when_forced(monkeypatch):
    monkeypatch.setenv("QURAN_CLI_ARABIC", "on")
    source = "بِسْمِ اللَّهِ"

    displayed = cli._format_arabic_text(source)

    assert displayed != source
    assert any("\uFE70" <= char <= "\uFEFF" for char in displayed)
