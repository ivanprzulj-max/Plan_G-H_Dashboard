@echo off
chcp 65001 >nul
title PGH scenarijski dashboard (ne zatvarajte dok radite)
cd /d "%~dp0"
rem Python: virtualno okruzenje repozitorija (.venv) ako postoji, inace "python" s PATH-a.
set "PY=python"
if exist "%~dp0..\.venv\Scripts\python.exe" set "PY=%~dp0..\.venv\Scripts\python.exe"
rem Master i mapa podataka grada: argumenti --master "putanja" --podaci "mapa" ili varijable okruzenja PGH_MASTER i PGH_PODACI.
rem Najjednostavnije: kopirajte predlozak\Pokreni_lokalno.cmd u korijen repozitorija i u njega upisite svoje putanje.
"%PY%" app.py %*
pause
