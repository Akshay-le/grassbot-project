@echo off
echo ============================================
echo   GrassBot Detection Server
echo ============================================
echo.
echo Installing requirements...
pip install -r requirements.txt

echo.
echo Starting server...
python detection_server.py
pause
