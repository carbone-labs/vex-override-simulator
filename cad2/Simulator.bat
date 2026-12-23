@echo off
rem VEX Otonom Simulatoru: cad2\.venv sanal ortamiyla acar
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo Sanal ortam yok. Once kurulum: python -m venv .venv ^&^& .venv\Scripts\python -m pip install -r gereksinimler.txt
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -m uygulama %*
