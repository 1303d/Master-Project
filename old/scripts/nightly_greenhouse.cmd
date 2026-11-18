@echo off
rem REMOVED 2026-11-18: Greenhouse feed taken out of the pipeline (task disabled; code moves to old/ in the
rem restructure; candidate for a future weekly refresh). Remove the next line only on purpose.
echo nightly_greenhouse removed 2026-11-18 (see docs/HANDOFF.md) & exit /b 0
rem Nightly task: Greenhouse -> clean -> dedupe -> extract (LiteLLM) -> ESCO/O*NET -> Supabase (see src/pipeline.py).
cd /d C:\master
"C:\Users\dhanu\AppData\Local\Programs\Python\Python311\python.exe" src\pipeline.py --max-new 30 >> reports\task_greenhouse.log 2>&1
