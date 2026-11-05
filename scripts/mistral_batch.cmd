@echo off
REM Mistral Large 4, prompt v8, 2,000-posting batch: 3 detached workers, same settings as the dev run.
REM Run from a normal Command Prompt (not VS Code):   C:\master\scripts\mistral_batch.cmd
REM Each worker runs in its own minimised window ("mistral shard 0/1/2"). Closing VS Code or this window does
REM not stop them. Stop all workers:   taskkill /FI "WINDOWTITLE eq mistral shard*" /T /F
REM Status:   "C:\Users\dhanu\AppData\Local\Programs\Python\Python311\python.exe" C:\master\scripts\batch_status.py
REM Safe to re-run: finished postings come from the cache (resume). Merge afterwards:
REM   "C:\Users\dhanu\AppData\Local\Programs\Python\Python311\python.exe" C:\master\scripts\make_batch_shards.py --merge
cd /d C:\master
set PY=C:\Users\dhanu\AppData\Local\Programs\Python\Python311\python.exe
set PYTHONIOENCODING=utf-8
git diff --quiet c37101f -- src/extract_skills.py prompts/skill_extraction_v8.txt
if errorlevel 1 (
  echo extract_skills.py or prompt v8 differs from commit c37101f - stopping. & exit /b 1
)
if not exist logs mkdir logs
echo start %date% %time% commit c37101f >> logs\batch_times.txt
for %%S in (0 1 2) do (
  start "mistral shard %%S" /min cmd /v:on /c ""%PY%" -u src\extract_skills.py --provider mistral --model mistral-large-4-0 --prompt prompts\skill_extraction_v8.txt --typed --types skill,knowledge,tool --delay 40 --postings data\processed\batch_v8_mistral\shard_%%S.csv --tag v8_batch2000_s%%S >> logs\batch_shard_%%S.log 2>&1 & echo shard %%S ended !date! !time! >> logs\batch_times.txt"
)
echo Started 3 workers (minimised windows "mistral shard 0/1/2"). Logs: C:\master\logs\batch_shard_0.log .. 2
