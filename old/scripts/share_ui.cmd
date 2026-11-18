@echo off
rem Share the UI with teammates: a password-protected server (UI_PASSWORD in the secrets file, see CLAUDE.md) on port 8770 plus a
rem Cloudflare quick tunnel. The https link is printed below and changes every run; close this window to stop sharing.
cd /d C:\master
if not defined TAXONOMY_ENV_FILE set "TAXONOMY_ENV_FILE=%USERPROFILE%\secrets\taxonomy.env"
findstr /b "UI_PASSWORD=" "%TAXONOMY_ENV_FILE%" >nul || (echo UI_PASSWORD is missing in %TAXONOMY_ENV_FILE% - refusing to share without a password & exit /b 1)
start "Skill UI server (shared)" /min "C:\Users\dhanu\AppData\Local\Programs\Python\Python311\python.exe" app\server.py --port 8770
"C:\Program Files (x86)\cloudflared\cloudflared.exe" tunnel --no-autoupdate --url http://127.0.0.1:8770
