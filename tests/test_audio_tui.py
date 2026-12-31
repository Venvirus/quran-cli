from quran_cli import audio_tui
from quran_cli.cli import main


def test_audio_ui_command_launches_player(monkeypatch):
    launched = []
    monkeypatch.setattr(audio_tui, "run", lambda: launched.append(True))
    assert main(["audio", "ui"]) == 0
    assert launched == [True]


def test_audio_player_alias_launches_player(monkeypatch):
    launched = []
    monkeypatch.setattr(audio_tui, "run", lambda: launched.append(True))
    assert main(["audio", "player"]) == 0
    assert launched == [True]


def test_audio_ui_does_not_initialize_database(monkeypatch):
    launched = []
    monkeypatch.setattr(audio_tui, "run", lambda: launched.append(True))
    import quran_cli.cli as cli
    monkeypatch.setattr(cli, "initialize_database", lambda path: (_ for _ in ()).throw(AssertionError("database should not initialize")))
    assert main(["audio", "ui"]) == 0
    assert launched == [True]
