@echo off
cd /d "%~dp0"
echo Stopping Hadoop daemons...

wsl -d Ubuntu-24.04 -u root -- service ssh start >nul 2>&1
wsl -d Ubuntu-24.04 -u hduser -- bash -lc "~/hadoop/sbin/stop-yarn.sh; ~/hadoop/sbin/stop-dfs.sh"
taskkill /FI "WINDOWTITLE eq EarthScape-WSL-KeepAlive*" /T /F >nul 2>&1

echo Hadoop stopped.
