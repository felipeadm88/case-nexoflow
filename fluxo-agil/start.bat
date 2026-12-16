@echo off
setlocal
cd /d "%~dp0"

REM Inicia o Fluxo Ágil (FastAPI + SQLite)
start "" python -m uvicorn app.main:app --host 127.0.0.1 --port 8010

REM Espera o servidor ficar pronto (ping de mais de 5 segundos pode ser necessario)
ping -n 8 127.0.0.1 > nul

REM Abre a aba no Chrome
set "CHROME=C:\Program Files\Google\Chrome\Application\chrome.exe"
if not exist "!CHROME!" set "CHROME=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
if exist "!CHROME!" (
  start "" "!CHROME!" http://127.0.0.1:8010
) else (
  start "" http://127.0.0.1:8010
)
endlocal
