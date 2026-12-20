@echo off
cd /d "%~dp0"
echo Stopping EarthScape web server, simulator, and Hadoop...

taskkill /FI "WINDOWTITLE eq EarthScape-Web*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq EarthScape-Sim*" /T /F >nul 2>&1
call "%~dp0hadoop_stop.bat"

echo All EarthScape processes stopped.
