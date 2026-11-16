@echo off
rem Starts the Giving Tree Routes page and opens it in the browser.
rem Close this window to stop it.
cd /d "%~dp0"
uv run streamlit run scripts/app_2026.py
pause
