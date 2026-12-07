@echo off
rem Drag your Jira CSV export onto this file, or run: map.bat your-export.csv
set "PY=python"
python --version >nul 2>nul || set "PY=py -3"
%PY% "%~dp0map.py" %*
if errorlevel 1 pause
