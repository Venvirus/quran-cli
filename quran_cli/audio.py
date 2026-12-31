"""Audio playback for the original Chichewa collection and EveryAyah recitations."""
from __future__ import annotations
import json, os, shutil, socket, subprocess, sys, time
from pathlib import Path

SURAH_AYAH_COUNTS = (
7,286,200,176,120,165,206,75,129,109,123,111,43,52,99,128,111,110,98,135,112,78,118,64,77,227,93,88,69,60,34,30,73,54,45,83,182,88,75,85,54,53,89,59,37,35,38,29,18,45,60,49,62,55,78,96,29,22,24,13,14,11,11,18,12,12,30,52,52,44,28,28,20,56,40,31,50,40,46,42,29,19,36,25,22,17,19,26,30,20,15,21,11,8,8,19,5,8,8,11,11,8,3,9,5,4,7,3,6,3,5,4,5,6
)
EVERYAYAH_RECITERS = {
"alafasy":("Mishary Rashid Alafasy","Alafasy_128kbps"),
"abdulbasit":("Abdul Basit (Murattal)","Abdul_Basit_Murattal_192kbps"),
"husary":("Mahmoud Khalil Al-Husary","Husary_128kbps"),
"minshawi":("Mohamed Siddiq Al-Minshawi","Minshawy_Murattal_128kbps"),
"sudais":("Abdur-Rahman as-Sudais","Abdurrahmaan_As-Sudais_192kbps"),
"shuraim":("Saud ash-Shuraim","Shuraim_128kbps"),
}
class AudioError(RuntimeError):
    """Audio catalogue or playback failure."""

def _catalogue_path():
    configured=os.environ.get("QURAN_CLI_AUDIO_CATALOG")
    candidates=[Path(configured).expanduser() if configured else None,
      Path(__file__).resolve().parent.parent/"quran.json",Path.cwd()/"quran.json",
      Path.home()/"quran-cli"/"quran.json", Path.home()/".local"/"share"/"quran-cli"/"quran.json", Path(sys.prefix)/"share"/"quran-cli"/"quran.json"]
    for path in candidates:
        if path and path.is_file(): return path
    raise AudioError("Chichewa audio catalogue quran.json was not found. Set QURAN_CLI_AUDIO_CATALOG.")

def load_chichewa_tracks():
    try: data=json.loads(_catalogue_path().read_text(encoding="utf-8"))
    except (OSError,json.JSONDecodeError) as exc: raise AudioError(f"Could not read Chichewa catalogue: {exc}") from exc
    if not isinstance(data,list): raise AudioError("Chichewa catalogue must be a JSON list.")
    tracks=[]
    for item in data:
        if not isinstance(item,dict): continue
        try: track={"id":int(item["id"]),"title":str(item["title"]),"url":str(item["url"])}
        except (KeyError,TypeError,ValueError): continue
        if track["id"]>0 and track["title"] and track["url"].startswith(("https://","http://")): tracks.append(track)
    return tracks

def reciter_choices():
    return [(key,value[0]) for key,value in EVERYAYAH_RECITERS.items()]

def _runtime_dir():
    # WSL installations may expose XDG_RUNTIME_DIR=/run/user/<uid> even
    # when that directory is absent or inaccessible. Fall back to a
    # per-user cache directory rather than failing audio playback.
    candidates = []
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        candidates.append(Path(runtime).expanduser() / "quran-cli")
    candidates.append(Path.home() / ".cache" / "quran-cli")

    errors = []
    for path in candidates:
        try:
            path.mkdir(parents=True, exist_ok=True, mode=0o700)
            if not path.is_dir() or not os.access(path, os.W_OK | os.X_OK):
                raise PermissionError(f"Runtime directory is not writable: {path}")
            return path
        except OSError as exc:
            errors.append(f"{path}: {exc}")

    raise AudioError("Could not create a writable audio runtime directory. " + "; ".join(errors))

def _mpv_request(command):
    """Send an mpv IPC command and return its JSON data field."""
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.settimeout(0.5)
    try:
        client.connect(str(_runtime_dir() / "mpv-audio.sock"))
        client.sendall((json.dumps({"command": command, "request_id": 1}) + "\\n").encode())
        response = client.makefile("r", encoding="utf-8").readline()
        if not response:
            return None
        payload = json.loads(response)
        if payload.get("error") != "success":
            return None
        return payload.get("data")
    except (OSError, ValueError, json.JSONDecodeError):
        return None
    finally:
        client.close()


def _send_mpv(command):
    client=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM); client.settimeout(1)
    try:
        client.connect(str(_runtime_dir()/"mpv-audio.sock"))
        client.sendall((json.dumps({"command":command})+"\n").encode()); return True
    except OSError: return False
    finally: client.close()

def _ensure_mpv():
    if not shutil.which("mpv"):
        raise AudioError("mpv is required. Install mpv and retry.")
    if _send_mpv(["get_property", "idle-active"]):
        return

    runtime = _runtime_dir()
    path = runtime / "mpv-audio.sock"
    log_path = runtime / "mpv.log"
    try:
        path.unlink(missing_ok=True)
        log_path.unlink(missing_ok=True)
    except OSError:
        pass

    # Ignore user mpv.conf and autoloaded scripts. A managed CLI player must
    # start predictably and expose its IPC socket regardless of desktop config.
    try:
        process = subprocess.Popen(
            [
                "mpv",
                "--no-config",
                "--no-video",
                "--idle=yes",
                "--force-window=no",
                f"--input-ipc-server={path}",
                f"--log-file={log_path}",
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        raise AudioError(f"Could not start mpv: {exc}") from exc

    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        if _send_mpv(["get_property", "idle-active"]):
            return
        exit_code = process.poll()
        if exit_code is not None:
            details = ""
            try:
                lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
                details = " " + " | ".join(lines[-8:])
            except OSError:
                pass
            raise AudioError(
                f"mpv exited during startup (code {exit_code}).{details}"
            )
        time.sleep(0.05)

    raise AudioError(
        "mpv did not expose its IPC socket within 3 seconds. "
        f"Inspect the log at {log_path}."
    )

def _play_source(source):
    _ensure_mpv()
    if not _send_mpv(["loadfile",source,"replace"]): raise AudioError("Could not communicate with mpv.")

def play_chichewa(surah):
    title=f"Surah {surah}"
    track=next((x for x in load_chichewa_tracks() if x["title"].casefold()==title.casefold()),None)
    if track is None:
        available=", ".join(x["title"].removeprefix("Surah ") for x in load_chichewa_tracks())
        raise AudioError(f"No Chichewa recording is listed for Surah {surah}. Available Surahs: {available}")
    _play_source(track["url"]); return track["title"]

def _everyayah_url(reciter,surah,ayah):
    if reciter not in EVERYAYAH_RECITERS: raise AudioError(f"Unknown EveryAyah reciter '{reciter}'.")
    return f"https://everyayah.com/data/{EVERYAYAH_RECITERS[reciter][1]}/{surah:03d}{ayah:03d}.mp3"

def play_everyayah(surah,ayah,reciter):
    if not 1<=surah<=114: raise AudioError("Surah must be between 1 and 114.")
    count=SURAH_AYAH_COUNTS[surah-1]
    if ayah is not None:
        if not 1<=ayah<=count: raise AudioError(f"Surah {surah} has {count} Ayahs; requested Ayah is invalid.")
        _play_source(_everyayah_url(reciter,surah,ayah)); return f"Surah {surah}, Ayah {ayah}"
    playlist=_runtime_dir()/f"everyayah-surah-{surah:03d}.m3u"
    entries=[_everyayah_url(reciter,surah,n) for n in range(1,count+1)]
    playlist.write_text("#EXTM3U\n"+"\n".join(entries)+"\n",encoding="utf-8")
    _play_source(str(playlist)); return f"Surah {surah} (all {count} Ayahs)"

def play_quran_foundation(surah, ayah, recitation_id):
    from .quran_foundation import fetch_recitation_audio
    if not 1 <= surah <= 114:
        raise AudioError("Surah must be between 1 and 114.")
    try:
        recitation_id = int(recitation_id)
    except (TypeError, ValueError) as exc:
        raise AudioError("Quran Foundation reciter must be a numeric recitation ID. List them with audio reciters --provider qf.") from exc
    if ayah is not None:
        if not 1 <= ayah <= SURAH_AYAH_COUNTS[surah - 1]:
            raise AudioError(f"Surah {surah} has {SURAH_AYAH_COUNTS[surah - 1]} Ayahs; requested Ayah is invalid.")
    files = fetch_recitation_audio(
        recitation_id,
        verse_key=f"{surah}:{ayah}" if ayah is not None else None,
        chapter_number=surah if ayah is None else None,
    )
    if ayah is not None:
        _play_source(files[0]["url"])
        return f"Surah {surah}, Ayah {ayah}"
    playlist = _runtime_dir() / f"qf-surah-{surah:03d}-{recitation_id}.m3u"
    playlist.write_text(
        "#EXTM3U\n" + "\n".join(item["url"] for item in files) + "\n",
        encoding="utf-8",
    )
    _play_source(str(playlist))
    return f"Surah {surah} ({len(files)} audio files)"


def playback_control(action):
    commands={"pause":["set_property","pause",True],"resume":["set_property","pause",False],"stop":["stop"]}
    if action not in commands: raise AudioError(f"Unsupported playback action: {action}")
    if not _send_mpv(commands[action]) and action!="stop":
        raise AudioError("No active Quran CLI mpv session. Start playback first.")

def list_audio(provider):
    if provider in ("all", "chichewa"):
        tracks = load_chichewa_tracks()
        print(f"Chichewa audio ({len(tracks)} recordings)")
        for track in tracks:
            print(f"  {track['title']}")
    if provider in ("all", "everyayah"):
        print("EveryAyah reciters")
        for key, name in reciter_choices():
            print(f"  {key:<12} {name}")
    if provider == "qf":
        from .quran_foundation import fetch_audio_recitations
        try:
            recitations = fetch_audio_recitations()
        except Exception as exc:
            raise AudioError(str(exc)) from exc
        print("Quran Foundation ayah-by-ayah recitations")
        for item in recitations:
            name = item.get("reciter_name") or item.get("translated_name") or "Unknown reciter"
            style = item.get("style") or "style not specified"
            print(f"  {item['id']:<5} {name} ({style})")
    elif provider == "all":
        print("Quran Foundation: use --provider qf (requires API credentials and content.audio.read scope).")
    return 0
