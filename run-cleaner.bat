@echo off
cd /d "%~dp0"
where py >nul 2>nul && (py -3 prune.py) || (python prune.py)
echo.
echo Live configs are in the "configs" folder. Open README.md for the list.
pause
