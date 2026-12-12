@echo off
cd /d "%~dp0"
echo Getting the latest changes from GitHub...
git pull --no-edit
echo.
echo Uploading your changes...
git add .
git commit -m "Gemini, channel name, streamers, channel link fix"
git push
echo.
if %errorlevel%==0 (echo DONE - your changes are on GitHub.) else (echo PUSH FAILED - copy the error above and send it to Claude.)
echo.
pause
