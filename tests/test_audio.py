import json
import pytest
from quran_cli import audio
from quran_cli.cli import main


def test_existing_chichewa_catalogue_is_loaded_without_rewriting_ids(tmp_path, monkeypatch):
    path=tmp_path/"quran.json"
    path.write_text(json.dumps([
        {"id":58,"title":"Surah 100","url":"https://example.org/100.mp3"},
        {"id":1,"title":"Surah 1","url":"https://example.org/001.mp3"},
    ]),encoding="utf-8")
    monkeypatch.setenv("QURAN_CLI_AUDIO_CATALOG",str(path))
    tracks=audio.load_chichewa_tracks()
    assert [x["id"] for x in tracks]==[58,1]
    assert audio.play_chichewa.__name__=="play_chichewa"


def test_everyayah_url_zero_pads_surah_and_ayah():
    assert audio._everyayah_url("alafasy",2,255).endswith("/Alafasy_128kbps/002255.mp3")


def test_everyayah_rejects_unknown_reciter():
    with pytest.raises(audio.AudioError,match="Unknown EveryAyah reciter"):
        audio._everyayah_url("unknown",1,1)


def test_everyayah_validates_ayah_number(monkeypatch):
    monkeypatch.setattr(audio,"_play_source",lambda source:None)
    with pytest.raises(audio.AudioError,match="has 7 Ayahs"):
        audio.play_everyayah(1,8,"alafasy")


def test_everyayah_chapter_playlist_contains_every_ayah(tmp_path,monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR",str(tmp_path))
    played=[]
    monkeypatch.setattr(audio,"_play_source",played.append)
    assert audio.play_everyayah(1,None,"alafasy")=="Surah 1 (all 7 Ayahs)"
    playlist=tmp_path/"quran-cli"/"everyayah-surah-001.m3u"
    lines=playlist.read_text(encoding="utf-8").splitlines()
    assert len(lines)==8
    assert lines[1].endswith("/001001.mp3")
    assert lines[-1].endswith("/001007.mp3")
    assert played==[str(playlist)]


def test_audio_reciters_command_lists_both_providers(tmp_path,capsys):
    assert main(["audio","reciters"])==0
    output=capsys.readouterr().out
    assert "Chichewa audio" in output
    assert "EveryAyah reciters" in output
    assert "alafasy" in output


def test_audio_play_rejects_ayah_for_chichewa(capsys):
    assert main(["audio","play","1:1"])==1
    assert "complete-Surah tracks" in capsys.readouterr().err


def test_audio_play_rejects_bad_reference(capsys):
    assert main(["audio","play","not-a-reference"])==2
    assert "Invalid audio reference" in capsys.readouterr().err

def test_runtime_dir_falls_back_when_xdg_runtime_is_inaccessible(tmp_path, monkeypatch):
    runtime = tmp_path / "runtime"
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(runtime))
    monkeypatch.setenv("HOME", str(home))

    original_mkdir = audio.Path.mkdir

    def deny_xdg_runtime(self, *args, **kwargs):
        if self == runtime / "quran-cli":
            raise PermissionError("not accessible in WSL")
        return original_mkdir(self, *args, **kwargs)

    monkeypatch.setattr(audio.Path, "mkdir", deny_xdg_runtime)
    assert audio._runtime_dir() == home / ".cache" / "quran-cli"

def test_ensure_mpv_uses_clean_config_and_waits_for_ipc(tmp_path, monkeypatch):
    launched = {}
    send_results = iter([False, True])

    class FakeProcess:
        def poll(self):
            return None

    def fake_popen(command, **kwargs):
        launched["command"] = command
        launched["kwargs"] = kwargs
        return FakeProcess()

    monkeypatch.setattr(audio.shutil, "which", lambda name: "/usr/bin/mpv")
    monkeypatch.setattr(audio, "_runtime_dir", lambda: tmp_path)
    monkeypatch.setattr(audio, "_send_mpv", lambda command: next(send_results))
    monkeypatch.setattr(audio.subprocess, "Popen", fake_popen)

    audio._ensure_mpv()

    assert "--no-config" in launched["command"]
    assert f"--input-ipc-server={tmp_path / 'mpv-audio.sock'}" in launched["command"]
    assert f"--log-file={tmp_path / 'mpv.log'}" in launched["command"]
    assert launched["kwargs"]["start_new_session"] is True


def test_ensure_mpv_reports_early_process_exit(tmp_path, monkeypatch):
    class ExitedProcess:
        def poll(self):
            return 4

    monkeypatch.setattr(audio.shutil, "which", lambda name: "/usr/bin/mpv")
    monkeypatch.setattr(audio, "_runtime_dir", lambda: tmp_path)
    monkeypatch.setattr(audio, "_send_mpv", lambda command: False)
    monkeypatch.setattr(audio.subprocess, "Popen", lambda *args, **kwargs: ExitedProcess())

    with pytest.raises(audio.AudioError, match="exited during startup"):
        audio._ensure_mpv()



def test_primary_chichewa_catalogue_matches_true_muslims_72_surah_coverage():
    tracks = audio.load_chichewa_tracks()
    surahs = {
        int(track["title"].removeprefix("Surah "))
        for track in tracks
        if track["title"].startswith("Surah ")
    }

    assert len(tracks) == 72
    assert surahs == set(range(1, 58)) | set(range(100, 115))
    assert all(
        track["url"].startswith(
            "https://www.truemuslims.net/Quran/Chichewa/"
        )
        for track in tracks
    )
    assert len({track["title"] for track in tracks}) == 72


def test_mpv_request_uses_newline_framing_and_returns_data(tmp_path, monkeypatch):
    import io

    class FakeSocket:
        def __init__(self, *args):
            self.sent = b""

        def settimeout(self, timeout):
            pass

        def connect(self, path):
            assert path == str(tmp_path / "mpv-audio.sock")

        def sendall(self, payload):
            self.sent = payload
            assert payload.endswith(b"\\n")

        def makefile(self, mode, encoding=None):
            return io.StringIO('{"request_id":1,"error":"success","data":42}\\n')

        def close(self):
            pass

    monkeypatch.setattr(audio, "_runtime_dir", lambda: tmp_path)
    monkeypatch.setattr(audio.socket, "socket", FakeSocket)
    assert audio._mpv_request(["get_property", "volume"]) == 42
