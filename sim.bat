@echo off
cd /d "%~dp0"
echo Starting EarthScape real-time stream simulator...
start "EarthScape-Sim" cmd /k "cd /d "%~dp0" && uv run --no-sync python -m ingestion.stream_sim --interval 2 --cities all"
