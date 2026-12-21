@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 (
    echo ERROR: Python 3.12 is required. Install Python 3.12 and try again.
    pause
    exit /b 1
  )
)
if "%AQUASENSE_PORT%"=="" set "AQUASENSE_PORT=8501"
echo Verifying dependencies...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check "pip>=26.2"
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo ERROR: Dependency installation failed. Check your internet connection and requirements.txt.
  pause
  exit /b 1
)
echo Starting AquaSense (Streamlit) at http://localhost:%AQUASENSE_PORT%
".venv\Scripts\python.exe" -m streamlit run streamlit_app.py --server.address 127.0.0.1 --server.port %AQUASENSE_PORT%
if errorlevel 1 (
  echo ERROR: AquaSense Streamlit application did not start. Review the error above.
  pause
  exit /b 1
)
endlocal
pause
