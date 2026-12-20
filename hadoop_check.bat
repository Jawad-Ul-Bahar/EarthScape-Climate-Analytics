@echo off
cd /d "%~dp0"
title EarthScape - Hadoop Check
echo ============================================================
echo   EarthScape - Hadoop Check
echo ============================================================
echo.
echo Java processes running in WSL2:
wsl -d Ubuntu-24.04 -u hduser -- bash -lc "jps"
echo.
echo Hadoop Streaming jar:
wsl -d Ubuntu-24.04 -u hduser -- bash -lc "ls ~/hadoop/share/hadoop/tools/lib/hadoop-streaming*.jar"
echo.
echo HDFS root folder:
wsl -d Ubuntu-24.04 -u hduser -- bash -lc "~/hadoop/bin/hdfs dfs -ls /"
echo.
echo Check finished. Take a screenshot of this window.
pause
