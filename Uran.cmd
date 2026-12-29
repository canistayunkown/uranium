@echo off
where py >nul 2>nul
if errorlevel 1 goto fallback
py -3 "%~dp0uran.py" %*
exit /b %errorlevel%
:fallback
python "%~dp0uran.py" %*
