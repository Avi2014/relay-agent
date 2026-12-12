@echo off
cd /d "%~dp0"
python -c "import launch; launch.portal()" || exit /b 1
start "" ".data\open.html"
python server.py
pause
