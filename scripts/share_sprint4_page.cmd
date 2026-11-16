@echo off
rem Share the Sprint 4 explainer page (site\sprint4\index.html) from this laptop via a Cloudflare quick tunnel.
rem Serves ONLY the site\sprint4 folder, on 127.0.0.1:8780. The https link is printed below; it changes every run
rem and stops working when this window closes or the laptop sleeps.
cd /d C:\master
start "Sprint 4 page server" /min "C:\Users\dhanu\AppData\Local\Programs\Python\Python311\python.exe" -m http.server 8780 --bind 127.0.0.1 --directory site\sprint4
"C:\Program Files (x86)\cloudflared\cloudflared.exe" tunnel --no-autoupdate --url http://127.0.0.1:8780
