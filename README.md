# Solitaire

A polished Windows desktop Klondike Solitaire game built with Python and Pygame.

## Features

- Main menu with New Game, Continue, Statistics, Settings, Help, and Exit.
- Draw 1 / Draw 3 modes.
- Fullscreen and windowed mode.
- Persistent settings, window size, statistics, and auto-saved current game.
- Unlimited undo, hints, auto-complete, timer, score, and move counter.
- Bundled generated assets: cards, card backs, suit icons, backgrounds, sounds, music, and app icon.
- PyInstaller packaging for a standalone Windows executable with no console window.

## Development Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python tools\generate_assets.py
python main.py
```

## Tests

```powershell
pytest
```

## Build Windows Executable

```powershell
build.bat
```

The executable is created at:

```text
dist\Solitaire\Solitaire.exe
```

Settings, saves, statistics, and logs are stored in:

```text
%APPDATA%\Solitaire
```
