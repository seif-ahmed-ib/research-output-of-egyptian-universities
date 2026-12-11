# Refresh and retry plan

This is a plan; no scheduled job has been created.

## Monthly refresh (Windows Task Scheduler)
Save as `refresh.cmd` in the project folder:

```
@echo off
cd /d "%~dp0"
call .venv\Scripts\activate
python -m src.pipeline collect --refresh || exit /b 1
python -m src.pipeline || exit /b 1
```

Register it for 03:00 on day 1 of each month (adjust the path):

```
schtasks /create /tn "Project23Refresh" /sc monthly /d 1 /st 03:00 /tr "C:\path\to\project\refresh.cmd"
```

## Retry and safety
- Each request has a timeout and up to `http.max_retries` attempts with exponential backoff. A numeric `Retry-After` can extend the wait. A value above 300 seconds stops collection with a recorded failure.
- A refresh writes new dated raw files and never overwrites old ones.
- A collection that stops early is recorded as `partial`; the pipeline keeps using the newest complete run.
- If any critical validation check fails, `data/final` keeps the previous release.
- Logs go to `logs/pipeline.log` with UTC timestamps. The API key and e-mail live only in `.env`.
- The Wikipedia page is downloaded once; later runs read the cached snapshot.
