@echo off
setlocal
cd /d "%~dp0"
title EarthScape - First Time Setup
color 0B

echo ============================================================
echo   EarthScape Climate Analytics - First Time Setup
echo   Climate monitoring and analysis dashboard
echo ============================================================
echo.
echo This will:
echo   1. Install all Python packages
echo   2. Create the .env file with secret keys
echo   3. Create the database and admin user
echo   4. Load the project data from the included backup
echo.
echo Before continuing, make sure MongoDB is installed and running.
echo.
pause

echo.
echo [1/4] Installing packages...
where uv >nul 2>nul
if not errorlevel 1 (
  uv sync
  if errorlevel 1 goto failed
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo Python was not found. Install Python 3.13 first, then run setup.bat again.
    pause
    exit /b 1
  )
  if not exist ".venv\Scripts\python.exe" python -m venv .venv
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
)
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

echo.
echo [2/4] Creating .env file...
if exist ".env" (
  echo .env already exists, keeping it as it is.
) else (
  set "ADMIN_EMAIL=admin@earthscape.org"
  set /p "ADMIN_EMAIL=Admin email [admin@earthscape.org]: "
  set "ADMIN_PASSWORD=admin12345"
  set /p "ADMIN_PASSWORD=Admin password [admin12345]: "
  "%PY%" scripts\make_env.py "%ADMIN_EMAIL%" "%ADMIN_PASSWORD%"
  if errorlevel 1 goto failed
)

echo.
echo [3/4] Checking MongoDB and creating database...
"%PY%" -c "import os; from dotenv import load_dotenv; load_dotenv(); from pymongo import MongoClient; MongoClient(os.getenv('MONGO_URI','mongodb://localhost:27017/earthscape_db'), serverSelectionTimeoutMS=8000).admin.command('ping'); print('MongoDB connection is working.')"
if errorlevel 1 (
  echo.
  echo MongoDB connection failed. Start the MongoDB service, or check the
  echo MONGO_URI in .env and Atlas Network Access, then run setup.bat again.
  pause
  exit /b 1
)
"%PY%" scripts\setup_db.py
if errorlevel 1 goto failed

echo.
echo [4/4] Loading project data from backup...
"%PY%" scripts\load_data_if_empty.py
if errorlevel 1 goto failed

echo.
echo ============================================================
echo   Setup complete.
echo   Now double-click run.bat to start EarthScape.
echo   Then open http://127.0.0.1:5000 and sign in with the
echo   admin email and password you set above.
echo ============================================================
echo.
pause
exit /b 0

:failed
echo.
echo Setup stopped because of the error above.
echo Take a screenshot of this window and check the message.
echo Your project files were not deleted.
pause
exit /b 1
