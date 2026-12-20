@echo off
cd /d "%~dp0"
title EarthScape - Run

if not exist ".env" (
  echo .env file was not found.
  echo Run setup.bat first, it installs packages and creates .env.
  pause
  exit /b 1
)

echo Starting EarthScape web server...
if exist ".venv\Scripts\python.exe" (
  start "EarthScape-Web" cmd /k "cd /d "%~dp0" && .venv\Scripts\python.exe run.py"
) else (
  start "EarthScape-Web" cmd /k "cd /d "%~dp0" && uv run --no-sync python run.py"
)

ping -n 5 127.0.0.1 >nul
start "" "http://127.0.0.1:5000"
echo.
echo EarthScape is starting at http://127.0.0.1:5000
echo To stop it, close the EarthScape-Web window or run stop.bat.
echo Hadoop is separate: run hadoop_start.bat only when you need Hadoop mode.
