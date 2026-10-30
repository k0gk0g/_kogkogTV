@echo off
cd /d "%~dp0"
if not exist ".env" (
  echo First setup: copy .env.example to .env and insert your OpenAI API key.
  pause
  exit /b 1
)
py -m pip install -r requirements.txt
if errorlevel 1 (
  echo Python setup failed. Install Python 3 from python.org and retry.
  pause
  exit /b 1
)
start "" http://127.0.0.1:8765
py app.py
pause
