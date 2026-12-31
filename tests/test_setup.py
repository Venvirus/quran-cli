import io

import pytest

from quran_cli import setup


class TTYInput(io.StringIO):
    def isatty(self):
        return True


def test_terms_are_skipped_when_explicitly_accepted(monkeypatch):
    monkeypatch.setattr(
        "builtins.input",
        lambda prompt: pytest.fail("input should not be requested"),
    )
    setup._confirm_content_terms(True)


def test_noninteractive_setup_requires_explicit_terms_flag(monkeypatch):
    monkeypatch.setattr(setup.sys, "stdin", io.StringIO(""))
    with pytest.raises(setup.ValidationError, match="--accept-content-terms"):
        setup._confirm_content_terms(False)


def test_interactive_terms_prompt_accepts_yes(monkeypatch, capsys):
    monkeypatch.setattr(setup.sys, "stdin", TTYInput(""))
    monkeypatch.setattr("builtins.input", lambda prompt: "yes")

    setup._confirm_content_terms(False)

    output = capsys.readouterr().out
    assert "Tanzil Project" in output
    assert "QuranEnc" in output
    assert "HadeethEnc" in output


def test_interactive_terms_prompt_cancels_by_default(monkeypatch):
    monkeypatch.setattr(setup.sys, "stdin", TTYInput(""))
    monkeypatch.setattr("builtins.input", lambda prompt: "no")

    with pytest.raises(setup.ValidationError, match="Setup cancelled"):
        setup._confirm_content_terms(False)
