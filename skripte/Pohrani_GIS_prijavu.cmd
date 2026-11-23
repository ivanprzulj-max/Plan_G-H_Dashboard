@echo off
chcp 65001 >nul
rem Sprema GIS prijavu u Windows Credential Manager (Windows dijalog; lozinka se ne upisuje ni u jednu datoteku).
rem Mapa podataka grada: varijabla PGH_PODACI ili argument --podaci "mapa".
set "PY=python"
if exist "%~dp0..\.venv\Scripts\python.exe" set "PY=%~dp0..\.venv\Scripts\python.exe"
"%PY%" "%~dp0pohrani_gis_prijavu.py" %*
pause
