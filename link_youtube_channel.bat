@echo off
cd /d "%~dp0"
echo Installing the Google sign-in libraries...
python -m pip install --quiet google-auth-oauthlib requests
echo.
echo A browser window will open. Sign in as the account that owns your channel.
echo If you see "Google hasn't verified this app", click Advanced, then Go to the app.
echo.
python scripts\get_youtube_refresh_token.py
echo.
pause
