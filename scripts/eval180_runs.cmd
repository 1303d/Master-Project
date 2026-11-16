@echo off
REM eval180 Task 2: prompts v8 + v9 on the 150 dev postings (Groq Qwen), loops until both finish (~5 days).
REM Safe to close and restart: everything resumes from the cache. Laptop must stay on and awake.
REM Progress: python scripts\run_eval180.py --status    Log: logs\eval180_runs.log
REM Stop:     taskkill /FI "WINDOWTITLE eq eval180 runs*" /T /F
title eval180 runs
cd /d C:\master
set PYTHONIOENCODING=utf-8
"C:\Users\dhanu\AppData\Local\Programs\Python\Python311\python.exe" -u scripts\run_eval180.py >> logs\eval180_runs.log 2>&1
