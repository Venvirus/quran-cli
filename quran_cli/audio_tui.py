"""Curses-based audio player with live status and keyboard controls."""
from __future__ import annotations

import curses
import random
import time

from . import audio


def _player_state() -> dict:
    state = {}
    for name in ("time-pos", "duration", "pause", "volume", "media-title"):
        value = audio._mpv_request(["get_property", name])
        if value is not None:
            state[name] = value
    return state


def _draw(stdscr, tracks, selected, state, message, bars, volume):
    height, width = stdscr.getmaxyx()
    stdscr.erase()

    def put(y, x, text, attr=0):
        if 0 <= y < height and x < width:
            try:
                stdscr.addnstr(y, max(0, x), str(text), max(0, width - max(0, x) - 1), attr)
            except curses.error:
                pass

    title_attr = curses.color_pair(3) | curses.A_BOLD
    put(1, 2, "QURAN CLI  /  AUDIO PLAYER", title_attr)
    put(2, 2, "Chichewa collection  •  TrueMuslims", curses.color_pair(1))
    put(4, 2, "LIBRARY", curses.A_BOLD)
    list_height = max(1, height - 14)
    offset = max(0, min(selected - list_height // 2, len(tracks) - list_height))
    for row, index in enumerate(range(offset, min(len(tracks), offset + list_height))):
        track = tracks[index]
        marker = "▶" if index == selected else " "
        attr = curses.A_REVERSE | curses.A_BOLD if index == selected else curses.A_NORMAL
        put(5 + row, 3, f"{marker}  {track['title']}", attr)

    panel_y = min(height - 8, 6 + list_height)
    put(panel_y, 2, "NOW PLAYING", curses.A_BOLD)
    current = state.get("media-title") or (tracks[selected]["title"] if tracks else "Nothing playing")
    put(panel_y + 1, 3, current, title_attr)
    duration = state.get("duration") or 0
    position = state.get("time-pos") or 0
    try:
        duration, position = float(duration), float(position)
    except (TypeError, ValueError):
        duration, position = 0, 0
    ratio = min(1.0, position / duration) if duration > 0 else 0
    bar_width = max(10, width - 18)
    filled = int(bar_width * ratio)
    put(panel_y + 2, 3, f"[{'█' * filled}{'░' * (bar_width - filled)}]")
    put(panel_y + 3, 3, f"{int(position // 60):02d}:{int(position % 60):02d}  /  {int(duration // 60):02d}:{int(duration % 60):02d}     Volume: {int(volume)}%")
    paused = state.get("pause", True)
    put(panel_y + 4, 3, "PAUSED" if paused else "PLAYING", curses.color_pair(3) | curses.A_BOLD)

    wave_y = min(height - 3, panel_y + 5)
    wave = "".join("▁▂▃▄▅▆▇█"[v] for v in bars)
    put(wave_y, 2, wave, curses.color_pair(1))
    put(height - 2, 2, "↑/↓ Select   ENTER Play   SPACE Pause   N Next   P Previous   +/- Volume   S Stop   Q Quit", curses.A_DIM)
    if message:
        put(height - 1, 2, message, curses.color_pair(3))
    stdscr.refresh()


def run() -> None:
    tracks = sorted(
        audio.load_chichewa_tracks(),
        key=lambda item: int(item["title"].removeprefix("Surah "))
        if item["title"].removeprefix("Surah ").isdigit() else 999,
    )
    if not tracks:
        raise audio.AudioError("No Chichewa recordings are available in the catalogue.")

    def app(stdscr):
        curses.curs_set(0)
        stdscr.keypad(True)
        stdscr.timeout(150)
        if curses.has_colors():
            curses.start_color()
            curses.use_default_colors()
            curses.init_pair(1, curses.COLOR_CYAN, -1)
            curses.init_pair(3, curses.COLOR_YELLOW, -1)

        selected = 0
        volume = 80
        message = "Select a recording and press ENTER to play."
        bars = [0] * 36
        playing = False

        def play(index):
            nonlocal selected, playing, message
            selected = index % len(tracks)
            surah_text = tracks[selected]["title"].removeprefix("Surah ")
            if not surah_text.isdigit():
                message = "Cannot identify Surah number from this catalogue title."
                return
            audio._play_source(tracks[selected]["url"])
            audio._send_mpv(["set_property", "volume", volume])
            playing = True
            message = f"Playing {tracks[selected]['title']}"

        while True:
            state = _player_state()
            if state.get("pause") is False and state.get("time-pos") is not None:
                bars = [random.randrange(1, 8) for _ in bars]
            else:
                bars = [max(0, value - 1) for value in bars]
            _draw(stdscr, tracks, selected, state, message, bars, volume)
            key = stdscr.getch()
            if key == -1:
                continue
            if key in (ord("q"), 27):
                break
            elif key in (curses.KEY_UP, ord("k")):
                selected = (selected - 1) % len(tracks)
                message = f"Selected {tracks[selected]['title']}"
            elif key in (curses.KEY_DOWN, ord("j")):
                selected = (selected + 1) % len(tracks)
                message = f"Selected {tracks[selected]['title']}"
            elif key in (10, 13, curses.KEY_ENTER):
                play(selected)
            elif key == ord(" "):
                paused = bool(state.get("pause", True))
                audio._send_mpv(["set_property", "pause", not paused])
                message = "Resumed" if paused else "Paused"
            elif key in (ord("n"), curses.KEY_RIGHT):
                play(selected + 1)
            elif key in (ord("p"), curses.KEY_LEFT):
                play(selected - 1)
            elif key in (ord("+"), ord("=")):
                volume = min(100, volume + 5)
                audio._send_mpv(["set_property", "volume", volume])
                message = f"Volume {volume}%"
            elif key in (ord("-"), ord("_")):
                volume = max(0, volume - 5)
                audio._send_mpv(["set_property", "volume", volume])
                message = f"Volume {volume}%"
            elif key == ord("s"):
                audio.playback_control("stop")
                playing = False
                message = "Playback stopped"

    try:
        curses.wrapper(app)
    finally:
        # The terminal UI owns the playback session: do not leave audio running
        # after the user exits, including when curses exits with an exception.
        audio.playback_control("stop")
