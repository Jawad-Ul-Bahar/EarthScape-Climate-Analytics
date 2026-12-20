@echo off
cd /d "%~dp0"
rem Registers EarthScape backup (daily) and ML retraining (weekly)
rem in Windows Task Scheduler. Run this file once as Administrator.
rem It uses uv if available; change the commands below if you use pip.

schtasks /Create /F /TN "EarthScape Daily Backup" /SC DAILY /ST 02:00 ^
  /TR "cmd /c cd /d \"%~dp0\" && uv run --no-sync python scripts\scheduler.py --once backup"

schtasks /Create /F /TN "EarthScape Weekly Retrain" /SC WEEKLY /D SUN /ST 03:00 ^
  /TR "cmd /c cd /d \"%~dp0\" && uv run --no-sync python scripts\scheduler.py --once retrain"

echo.
echo Tasks registered. Check them in Task Scheduler:
echo   EarthScape Daily Backup   - every day at 02:00
echo   EarthScape Weekly Retrain - every Sunday at 03:00
echo To run the scheduler manually instead: python scripts\scheduler.py
pause
