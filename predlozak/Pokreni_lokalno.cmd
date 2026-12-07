@echo off
chcp 65001 >nul
rem Osobni pokretac dashboarda za jedan grad. Kopirajte u korijen repozitorija kao Pokreni_lokalno_<grad>.cmd
rem (git takve datoteke ne prati) i upisite putanje. Putanje ostaju na vasem racunalu.
set "PGH_MASTER=C:\POPUNI\putanja\do\MasterSheet_Grad.xlsx"
set "PGH_PODACI=C:\POPUNI\putanja\do\mape_podataka_grada"
call "%~dp0app\Pokreni_dashboard.cmd"
