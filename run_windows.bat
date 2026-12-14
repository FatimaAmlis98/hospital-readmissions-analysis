@echo off
REM One-click setup and run on Windows. Double-click this file, or run it from a terminal.
cd /d "%~dp0"
if not exist .venv (
  echo Creating virtual environment with Python 3.12...
  py -3.12 -m venv .venv || (echo Python 3.12 not found. Install it from python.org, then run this again. & pause & exit /b 1)
)
.venv\Scripts\python -m pip install --upgrade pip -q
.venv\Scripts\python -m pip install -r requirements.txt -q
.venv\Scripts\python run_all.py %*
pause
