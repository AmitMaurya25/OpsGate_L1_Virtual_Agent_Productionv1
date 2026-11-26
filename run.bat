@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
)

call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist ".env" copy ".env.example" ".env" >nul

set PYTHONPATH=src
pytest -q
start "OpsGate User Portal (8501)" cmd /k ".venv\Scripts\python.exe -m streamlit run src/user_app.py --server.port 8501"
start "OpsGate Developer Portal (8502)" cmd /k ".venv\Scripts\python.exe -m streamlit run src/dev_app.py --server.port 8502"
endlocal
