@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title PGH scenarijski dashboard - postavljanje
rem Postavljanje jednom po racunalu: Python okruzenje, paketi i proba cijelog postupka na izmisljenom gradu.
rem   Postavi.cmd         uz pitanje na kraju (pokrenuti demo dashboard?)
rem   Postavi.cmd tiho    bez pitanja i bez cekanja na tipku (npr. kad ga pokrece Claude Code)
rem Radna mapa za kopije Mastera: C:\pgh-rad, ili varijabla okruzenja PGH_RAD (mapa izvan OneDrivea).
set "TIHO="
if /i "%~1"=="tiho" set "TIHO=1"
set "RC=0"
if not defined PGH_RAD set "PGH_RAD=C:\pgh-rad"
set "DEMO=%PGH_RAD%\demo"
set "PYTHONIOENCODING=utf-8"
echo.
echo  PGH scenarijski dashboard - postavljanje ^(jednom po racunalu^)
echo  ------------------------------------------------------------
echo  1/3  Python okruzenje i paketi
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul
if errorlevel 1 goto :nema_pythona
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto :greska
set "PY=%~dp0.venv\Scripts\python.exe"
"%PY%" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 goto :greska
echo  2/3  Proba na izmisljenom gradu ^(%DEMO%^): Master, motor, provjere, parametri
if not exist "%DEMO%\MasterSheet_Demo.xlsx" "%PY%" demo\izradi_demo_master.py "%DEMO%"
if errorlevel 1 goto :greska
"%PY%" skripte\izgradi.py --podaci "%DEMO%\podaci" --master "%DEMO%\MasterSheet_Demo.xlsx" --definicija demo\definicija_grada.py --rad "%DEMO%"
if errorlevel 1 goto :greska
echo.
echo  3/3  Sve radi.
echo       Demo dashboard:  app\Pokreni_dashboard.cmd --master "%DEMO%\poslije\MasterSheet_Demo.xlsx" --podaci "%DEMO%\podaci"
echo       Za svoj grad:    otvorite ovu mapu u Claude Codeu i napisite  /pgh-dashboard ^<grad^>   ^(ili slijedite UPUTA.md^)
echo.
if defined TIHO goto :kraj
choice /C DN /M "  Pokrenuti demo dashboard sada"
if errorlevel 2 goto :kraj
call app\Pokreni_dashboard.cmd --master "%DEMO%\poslije\MasterSheet_Demo.xlsx" --podaci "%DEMO%\podaci"
goto :izlaz
:nema_pythona
echo.
echo  Python 3.12 ili noviji nije pronaden. Instalirajte ga s https://www.python.org/downloads/
echo  ^(pri instalaciji ukljucite "Add python.exe to PATH"^), otvorite novi prozor i ponovite.
set "RC=1"
goto :kraj
:greska
echo.
echo  Postavljanje nije proslo. Procitajte poruku iznad; ceste uzroke navodi UPUTA.md, dio G.
set "RC=1"
:kraj
echo.
if not defined TIHO pause
:izlaz
exit /b %RC%
