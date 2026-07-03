@echo off
setlocal
cd /d "%~dp0"

python tools\generate_assets.py
if errorlevel 1 exit /b 1

python -m PyInstaller Solitaire.spec --clean --noconfirm
if errorlevel 1 exit /b 1

echo.
echo Build complete: dist\Solitaire\Solitaire.exe
