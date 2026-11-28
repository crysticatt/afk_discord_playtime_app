@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.10+ is needed only to build from source.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
if errorlevel 1 goto :error
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto :error
python -m PyInstaller --noconfirm --clean --onefile --windowed --name GameTimeGrinder --collect-all pystray --collect-all pypresence --collect-all PIL app.py
if errorlevel 1 goto :error
echo.
echo Standalone EXE: dist\GameTimeGrinder.exe
pause
goto :eof
:error
echo Build failed. Check the error above.
pause
exit /b 1
