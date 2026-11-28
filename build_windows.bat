@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
    echo Python launcher "py" was not found. Install Python 3.10+ first.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv
    if errorlevel 1 goto :error
)

call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
if errorlevel 1 goto :error
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto :error

python -m PyInstaller --noconfirm --clean --onefile --windowed --name GameTimeGrinder --collect-all customtkinter --collect-all darkdetect --collect-all packaging --collect-all typing_extensions --collect-all pystray --collect-all pypresence app.py
if errorlevel 1 goto :error

echo.
echo Build complete: dist\GameTimeGrinder.exe
pause
goto :eof

:error
echo.
echo Build failed. Check the error above.
pause
exit /b 1
