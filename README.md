# Lilt for Linux (`Lyrics_Linux`)

Word-by-word animated lyrics player for Linux (Wayland & X11), ported from [Lilt](https://github.com/nitrimandylis/lilt) with all **9 animation styles**, native **MPRIS2** player detection, **Cider** Apple Music TTML support, **LRCLIB** fallback, **Auto Sync** album-art colors, Bluetooth latency compensation, and display-sleep inhibition.

## Features

- **Any Linux media player (MPRIS2 over D-Bus):** Spotify, Cider, Firefox, Chrome/Chromium, YouTube Music, VLC, Rhythmbox, Amberol, Strawberry, Elisa, MPV, and more.
- **Word-timed & line-timed lyrics:**
  - **LRCLIB** (`lrclib.net`) out of the box — no account or token required.
  - **Cider** local API (`127.0.0.1:10767`) for Apple Music syllable/word-timed TTML lyrics when an app token is configured.
- **18 animation styles:**
  - *Original 9:* **Constellation**, **Ship**, **Visual**, **Fisheye**, **Fisheye Visual**, **Codestyle**, **Codestyle Visual**, **Branches**, **Web**
  - *Classic / Normal:* **Apple Music**, **Spotify**, **Minimal**, **Karaoke**, **Cinema**
  - *Modern / Expressive:* **Kinetic**, **Neon**, **Wave**, **Typewriter**
- **Auto Sync album colors:** extracts palette from Cider artwork or MPRIS `mpris:artUrl` (local or remote).
- **Bluetooth latency compensation:** detects Bluetooth PipeWire/PulseAudio sinks and adds `+0.20 s` automatically, plus manual delay slider (`-0.50 s` to `+1.00 s`).
- **Display awake:** inhibits screen sleep via `org.freedesktop.ScreenSaver` while the lyrics window is open.
- **System tray + Settings panel** (works with or without a tray extension on GNOME Wayland).

> **Note on Linux Lock Screen:** Unlike macOS's private SkyLight API, Linux Wayland/GNOME compositors strictly isolate the lock screen from user applications for security. Lilt for Linux provides **Fullscreen mode** (`F` / `F11` / double-click) and **Always-on-Top overlay mode** (`O`) instead.

## Requirements

- Python 3.10+
- `PySide6` (Qt 6)
- `Pillow` (for Auto Sync album art colors)
- `dbus-python` (for MPRIS2 & ScreenSaver inhibition)

## Usage

```bash
./run.sh                  # Launch Lilt
./run.sh --demo           # Launch with built-in sample lyrics (no player needed)
./run.sh --fullscreen     # Start directly in fullscreen
./run.sh --style Ship     # Start with a specific style
./run.sh --playlists      # Open Spotify Playlist Studio on launch
./run.sh --selftest       # Run parser, palette, icon & geometry self-tests
./run.sh --preview /tmp/frame.png 5.5 1512 982 Constellation
```

Optional desktop installation (adds `lilt` command to `~/.local/bin` and app icon to your launcher):

```bash
./install.sh
```

## Keyboard Shortcuts (in Lyrics Window)

| Key | Action |
|---|---|
| `←` / `→` or `[` / `]` | Cycle through all 18 styles |
| `1` – `9` | Jump to styles 1–9 |
| `F` / `F11` / Double-click | Toggle Fullscreen |
| `O` | Toggle Always-on-Top |
| `M` / `S` / Right-click | Open Settings panel / context menu |
| `D` | Toggle Demo mode |
| `Space` | Play / Pause active MPRIS player |
| `Esc` | Exit Fullscreen |

## Spotify Playlist Studio (Generator & Deduplicator)

Ode includes a native PySide6 **Spotify Playlist Studio** accessible via `./run.sh --playlists` (or `ode --playlists`) and from the system tray menu (**Spotify Playlist Studio…**).

### Setup
1. Create an app in the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard).
2. Add `http://127.0.0.1:8888/callback` as a **Redirect URI**.
3. Copy your **Client ID** into the Playlist Studio auth bar or set `ODE_SPOTIFY_CLIENT_ID` (see `.env.example`).
4. Click **Conectar Spotify** to complete the OAuth 2.0 PKCE flow (tokens are stored locally in `~/.config/ode/spotify_session.json` with `0600` permissions and refreshed automatically).

### Capabilities & Known Limitations
- **Seeds & Now Playing:** Generate candidates from songs, artists, mood/genre tags, or one-click from the currently playing track in Ode.
- **Anti-cloning & Pure Curation:** Deduplicates internal tracks (by Spotify ID and ISRC), excludes tracks present in selected playlists, remembers session-dismissed tracks, and filters by explicit content, popularity range, and target count.
- **Chunked Export:** Creates new playlists or appends to existing ones in batches of 100 tracks with `429 Retry-After` handling and a final export summary.
- **Spotify API Note:** Because Spotify restricted `/v1/recommendations` and `/v1/audio-features` for newer apps, candidate discovery uses Spotify Search and Artist Top Tracks combined with Ode's local curation engine.

### Running Tests
```bash
.venv/bin/python -m unittest discover -s tests -v
```
