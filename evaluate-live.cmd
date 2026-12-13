@echo off
setlocal
cd /d "%~dp0"
echo Relay - optional live classification benchmark
echo This sends 20 synthetic reports to Gemini and uses your API quota.
echo No saved cases are sent. Use a free-tier project.
choice /c YN /n /m "Run the benchmark? [Y/N] "
if errorlevel 2 exit /b 0
python -X utf8 -u evaluate.py --live
if errorlevel 1 (
    echo The live run did not complete cleanly. Review the message above before retrying.
) else (
    echo Results saved to evaluation\live.json
)
pause
