# Workflow State — OpsNexus Vercel 500 Fix (root app.py)

## STATUS: COMPLETE

## Objective
Fix `FUNCTION_INVOCATION_FAILED` (500) crash on `opsnexusadmin` deployment `abe1cd4` by resolving the unresolved merge conflict that made `app.py` unimportable, audit DB/file write paths for read-only serverless dirs, verify Flask `app` export + Vercel routing, run local compile/import checks, and list required Vercel env vars + modified files.

## Root cause (fixed)
`app.py` was in git `UU` (unmerged) state — an unresolved merge conflict:
- Line 1: `<<<<<<< HEAD` → `SyntaxError: invalid syntax` at import → cold-start import failure → Vercel `FUNCTION_INVOCATION_FAILED` 500.
- The file contained TWO complete app copies: HEAD (lines 2–5232, has all Dashboard/AI Slide/theme/modal features per workflow_state) and abe1cd4 (lines ~5264–10466, duplicate).
- Resolution: kept HEAD content (lines 2–5232), dropped conflict markers + the abe1cd4 duplicate block, restored the missing `app.run(...)` at end.
- Result: `python -m py_compile app.py` exit 0; `import app` OK; `app` export = `<Flask 'app'>`; `DB_NAME` resolves to project dir locally (writes to /tmp only when `VERCEL=1`, guarded by `os.path.exists`).

## Write-path audit (read-only serverless safe)
- SQLite `fu_infotech.db`: `DB_NAME = APP_DIR/fu_infotech.db` locally; on Vercel (`VERCEL==1`) → `/tmp/fu_infotech.db`, copied once from repo source if missing. All `sqlite3.connect(DB_NAME)` calls happen inside route handlers, not at import.
- `set_user_theme()`: writes to `user_themes` table inside DB_NAME — request-time only, safe on /tmp copy.
- AI Slide `slide_save()` / `slide_kv_*`: writes `/tmp/opsnexus_slide_db.json` (tempfile.gettempdir) — request-time only; degrades to Upstash Redis if `UPSTASH_REDIS_REST_URL`/`TOKEN` set, else in-memory-ish JSON. Safe.
- `send_file(DB_NAME, ...)` backup: read-only stream of the live DB. Safe.
- No `logging.FileHandler`, `open(..., 'w'/'a')`, or `makedirs` at module import level. No writes to APP_DIR at import time.

## Vercel routing
`vercel.json` (unchanged): `@vercel/python` build on `app.py`, route `/(.*)` → `app.py`. Flask `app` export matches cleanly.

## Required Vercel Environment Variables (Project Settings → Env Vars)
- `SECRET_KEY` — Flask session signing (REQUIRED; do not leave default in prod)
- `ADMIN_IDENTIFIER` — owner/login email (REQUIRED)
- `ADMIN_PASSWORD` — owner/login password (REQUIRED)
- `VERCEL=1` — set automatically by Vercel; triggers /tmp DB path
- `FLASK_DEBUG=1` — optional, local dev only (omit on prod)
Optional (AI Slide; graceful degradation if absent):
- `GEMINI_API_KEY`, `PEXELS_API_KEY`
- `UPSTASH_REDIS_REST_URL` + `UPSTASH_REDIS_REST_TOKEN` (persistent slide storage; else /tmp JSON)
- `DAILY_LIMIT` (default 5), `DAILY_REGEN` (default 40)

## Files Modified
- `app.py` only — resolved merge conflict (kept HEAD feature version, removed `<<<<<<< HEAD`/`=======`/`>>>>>>> abe1cd4` markers + duplicate abe1cd4 block, restored `app.run()`). No new files. `vercel.json` and `requirements.txt` unchanged.

## Next step for clean redeploy
Commit & push the resolved `app.py` to `main`; ensure the 3 required env vars above are set in the Vercel project; redeploy deployment `abe1cd4` (or new). Login/auth/sessions preserved (session cookie SameSite=Lax, 12h lifetime untouched).
