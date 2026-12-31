<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:0f766e,100:14b8a6&height=140&section=header"/>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Quran-CLI%20Player-0d9488?style=for-the-badge"/>
  <img src="https://img.shields.io/badge/Terminal-Powered-black?style=for-the-badge"/>
  <img src="https://img.shields.io/badge/Status-Active-success?style=for-the-badge"/>
</p>

<br/>

<h1 align="center">🕌 Quran CLI Player</h1>

<p align="center">
A lightweight and elegant Qur’an audio player designed for the terminal,  
focused on performance, clarity, and a smooth listening experience.
</p>


## Features

- 🎧 72 Surahs (Chichewa audio collection)  
- 🔄 Autoplay next Surah  
- ⏯️ Pause and resume playback    
- ⚡ Lightweight and fast  
- 🖥️ Built for Termux and Linux environments  
- 🔊 High-quality audio playback using `mpv`  


## Scope

This version currently supports **72 Surahs (Chichewa)**.  
Full Qur’an (114 Surahs) support will be added in future updates.


## Controls

- ↑ / ↓ → Navigate Surahs  
- ENTER → Play selected Surah  
- SPACE → Pause / Resume  
- n → Next Surah  
- q → Quit  


## Architecture

- UI Layer → Terminal-based interface  
- Audio Engine → mpv for playback  
- Data Source → JSON-based Surah list  
- Control System → Real-time command handling  


## Quick Start

1. Clone the repository  
2. Install dependencies (Python + mpv)  
3. Run the application using the main script  


## Roadmap

- Supports only 72 Surah
– Arabic – Chichewa Recitation   
- Offline download mode  
- Mobile application support  
- Streaming and cloud integration  


## Contributing

Contributions are welcome. Areas of improvement include:

- UI/UX enhancements  
- Performance optimization  
- Feature expansion  
- Audio quality improvements 
- Multiple reciters
– Full 114 Surah support



## 🤲 Acknowledgment

> “And whoever does good, it is for his own soul…”  
> — Qur’an 45:15  


<p align="center">
<b>Built with intention. Designed for impact. 🕌</b>
</p>

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:14b8a6,100:0f766e&height=120&section=footer"/>
</p>

## Quran text translations (new)

quran-cli now includes an independent QuranEnc integration for downloading
published translations into a local SQLite database. The existing Chichewa
audio player and playback controls remain unchanged.

See [ISLAMHOUSE.md](ISLAMHOUSE.md) for setup, commands, attribution, update
requirements, and content-handling conditions.

Quick start:

```sh
python quranenc.py list --language en
python quranenc.py sync english_rwwad --surah 1
python quranenc.py read 1 --translation english_rwwad
```

Downloaded translations are runtime data and must not be committed to Git.
