@echo off
cd /d "%~dp0"
echo [1/2] Starting Local IoT Gateway (gateway.py)...
start "Greenhouse Gateway" cmd /k python gateway.py
timeout /t 2 /nobreak >nul
echo [2/2] Starting Streamlit Dashboard (app_streamlit.py)...
python -m streamlit run app_streamlit.py
