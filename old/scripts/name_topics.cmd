@echo off
REM Topic naming (src/name_topics.py) on the Groq free tier, repeated until every batch is cached.
REM Groq's daily token limit (rolling 24 h) may stop a run; the next pass resumes from the cache.
REM Stop:  taskkill /FI "WINDOWTITLE eq topic naming*" /T /F
cd /d C:\master
set PYTHONIOENCODING=utf-8
:again
"C:\Users\dhanu\AppData\Local\Programs\Python\Python311\python.exe" -u src\name_topics.py >> logs\name_topics.log 2>&1
if exist reports\sprint4_naming_v2\topic_names.csv goto done
echo pass ended %date% %time%, waiting 10 min >> logs\name_topics.log
timeout /t 600 /nobreak > nul
goto again
:done
echo naming finished %date% %time% >> logs\name_topics.log
