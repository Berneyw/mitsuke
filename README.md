# Mitsuke

A multi-language dictionary overlay that works on top of games and any other Windows app. Hold a key, point at a word on screen, and a card appears next to it with translations, word forms, articles (`der` / `die` / `das`), definitions, pronunciation, and examples — without leaving the game.

**Currently supported languages:** German (`de`), Japanese (`ja`), and Korean (`ko`) with English definitions (switchable on the fly in Settings).

![Word card over a game](docs/screenshots/game-card.png)

## Features

- **Multi-language support**: switch the learning language on the fly in Settings without restarting (currently **German**, **Japanese**, and **Korean**).
- **Reads any text on screen** with Windows' built-in text recognition (OCR) — game dialogue, menus, videos, anything that isn't selectable text.
- **Understands real sentences** (German): phrases (*auf jeden Fall*), separable verbs split across a sentence (*räume … auf* → **aufräumen**), verbs with prepositions, compound words, inflected forms, and words broken across lines.
- **Highlights what it read**: the word under the cursor and the words linked to it, such as the particle of a separable verb.
- **Offline dictionary + online fallback**: offline Wiktionary database for German (about 200,000 entries, 1.2 million word forms, plus compound breakdown), with online `en.wiktionary.org` lookup as a fallback for German and as the lookup source for the other supported languages.
- **Customizable hotkeys**: bind bare modifiers (`Shift`, `Ctrl`, `Alt`), single keys (`F1`–`F12`, `Space`, `Tab`, letters, digits), combinations (`Ctrl+Q`, `Alt+Shift+D`), or mouse buttons (`Mouse 4`, `Mouse 5`, `Middle Mouse`) — independent of your active keyboard layout — or disable individual actions.
- **Translate whole sentences** with a second key (`Ctrl` by default): hold it over a sentence and its translation appears, into English or another language of your choice (via Google Translate, online). In a full-screen game the picture pauses while the key is held, so tooltips that vanish as soon as the mouse moves can be read — and looked up word by word — at leisure.
- **Translate the whole screen** by holding `Alt` (configurable): Mitsuke freezes the monitor, reads visible text in small OCR tiles, and presents the translation on a scrollable glass panel.
- **Pin a card** with a double-tap of the key to scroll it, move it, copy it, and save the word.
- **Pronunciation**: plays native-speaker recordings from Wikimedia Commons or Windows' built-in voice for the active learning language, with live volume control and IPA display.
- **History** of every word you looked up, with the sentence it was in and how often it came up.
- **My Words**: saved words with the sentence they came from, SM-2 spaced-repetition review, and Anki export.
- **Modern translucent interface** rendered on the GPU (Liquid Glass shaders + Windows Acrylic/Mica), dark and light appearance, and accessibility options (reduce transparency, increase contrast, reduce motion).
- **Updates** from GitHub Releases, verified with SHA-256.

## Screenshots

| | |
|---|---|
| ![Lookup](docs/screenshots/lookup.png) | ![My Words](docs/screenshots/my-words.png) |
| **Lookup** — search any word or phrase | **My Words** — saved words and review |
| ![Dictionary](docs/screenshots/dictionary.png) | ![Settings](docs/screenshots/settings.png) |
| **Dictionary** — offline data and sources | **Settings** — scanning, card and appearance |
| ![Pinned card](docs/screenshots/pinned-card.png) | ![Card preview](docs/screenshots/settings-card-preview.png) |
| **Pinned card** — stays open, scrolls, saves | **Card preview** — updates live with the settings |

<p align="center"><img src="docs/screenshots/tray-menu.png" alt="Tray menu" width="340"><br><b>Tray menu</b></p>

## Getting started

1. Download `MitsukeSetup-*.exe` from [Releases](../../releases) and run it — it installs for your user only, no administrator rights needed, and adds Mitsuke to the Start menu. It lives in the tray.
   Prefer no installer? Take `Mitsuke-*-win64.zip`, unzip it anywhere, and run `Mitsuke.exe`.
   Your settings and words are kept in `%APPDATA%\Mitsuke`, also when you uninstall.
2. On first start Mitsuke offers to install Windows' text recognition component for your active language (a few MB) and, for German, to download the offline dictionary (about 55 MB; rebuilt from Wiktionary every month).
3. In the game, use **borderless windowed** mode, hold your **Scan key** (`Shift` by default — configurable in **Settings → Scanning**), and point at a word.

Requires Windows 10 or 11 (64-bit).

## Building from source

- Python 3.10–3.14 (64-bit).
- `run_dev.bat` installs the requirements and starts the app (or run `python main.py`).
- `build_exe.bat` (or `python -m PyInstaller --noconfirm --clean Mitsuke.spec`) builds `dist\Mitsuke\Mitsuke.exe` (keep the whole folder together); with [Inno Setup 6](https://jrsoftware.org/isinfo.php), `iscc /DAppVersion=3.0 installer\Mitsuke.iss` then makes `dist\MitsukeSetup-3.0.exe`.
- `python tools/make_icons.py` redraws the small icon sizes (16–48 px) in `assets/icon.ico`.
- The UI is Qt Quick (PySide6). The glass shader in `gui/qml/Mitsuke/shaders` is precompiled; after editing `glass.frag`, rebuild it with `pyside6-qsb` (from PySide6-Addons):

  ```
  pyside6-qsb --glsl "150,300es" --hlsl 50 --msl 12 -o glass.frag.qsb glass.frag
  ```

- Pushing a tag such as `v3.0` builds the app on GitHub Actions and publishes a release.
- The `dictionary` workflow rebuilds the offline German dictionary from Wiktionary (monthly, or on demand) and publishes it as the `dictionary` pre-release that the app downloads.

| Path | Contents |
|---|---|
| `main.py` | app core: hotkeys → OCR → lookup → card |
| `langs.py` | language registry (`de`, `ja`, `ko`) and translation target languages |
| `hotkeys.py` | hotkey normalization, parsing, formatting, and Win32 key/mouse state matching |
| `ocrword.py` | screen capture, Windows OCR, context around the cursor |
| `dictcore.py`, `engine.py`, `build_dict.py`, `online.py` | dictionary: parsing, phrases, offline DB, Wiktionary online fallback |
| `translate.py` | sentence and whole-screen translation with local cache |
| `render.py` | word card model shared by the window and the overlays |
| `words.py` | My Words, history, SM-2 spaced repetition, and Anki export |
| `gui/` | interface: Python ↔ QML bridge, overlays, audio/TTS, Windows materials, QML components and shader |
| `tests/` | unit tests and OCR accuracy benchmarks on synthetic and real game frames |

## Data and privacy

Settings, offline dictionary data, saved words, history, cached translations/audio, and the log stay on your computer in `%APPDATA%\Mitsuke`.
Screen captures are processed locally and never sent anywhere; the strip around an unrecognized word is kept locally (`notfound`, the last 300) to help improve recognition. Network requests: sentences/screen text translated via the sentence or whole-screen hotkeys are sent to Google Translate (`translate.googleapis.com`); online word lookups go to `en.wiktionary.org` (when a word isn't in the offline dictionary or when the active language uses online lookup); pronunciation recordings are fetched on demand from Wikimedia Commons (`upload.wikimedia.org`); plus dictionary downloads and GitHub Releases update checks.

Dictionary data © Wiktionary contributors, licensed under CC BY-SA 4.0, via [kaikki.org](https://kaikki.org).
