@echo off
cd /d "%~dp0"
echo Starting WSL2 Ubuntu-24.04 and Hadoop daemons...

start "EarthScape-WSL-KeepAlive" /min wsl -d Ubuntu-24.04 -u hduser -- sleep infinity
ping -n 3 127.0.0.1 >nul

wsl -d Ubuntu-24.04 -u root -- service ssh start
wsl -d Ubuntu-24.04 -u hduser -- bash -lc "~/hadoop/sbin/start-dfs.sh && ~/hadoop/sbin/start-yarn.sh"
ping -n 5 127.0.0.1 >nul

echo Running Java processes in WSL2:
wsl -d Ubuntu-24.04 -u hduser -- bash -lc "jps"
echo HDFS UI: http://localhost:9870  YARN UI: http://localhost:8088
