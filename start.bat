@echo off
cd /d "%~dp0"
if not exist .venv (
  echo First run: setting things up...
  py -m venv .venv || python -m venv .venv
  .venv\Scripts\pip install -r requirements.txt
)
.venv\Scripts\python run.py
pause
