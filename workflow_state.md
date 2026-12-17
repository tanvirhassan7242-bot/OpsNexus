# Workflow State - OpsNexus Live Animated Dashboard

## Objective
Replace the main Dashboard (`tab == 'overview'`) view with a live, animated dashboard matching the reference image (`C:\Users\tanvi\Downloads\arox-NMDT2S6rCM.png`), placed right at the front/main entry of Dashboard, preserving the nav shell, auth/login flow, and all other routes/pages.

## Reference Image Layout (from user description)
- Top breadcrumb/action strip: `General Settings`, `Print`, relevant dashboard actions
- Top row: 4 KPI cards — Active Users (circular progress ring), New Users (progress bar), Deactive Users (circular progress ring), Total Users (progress bar)
- Middle row: 3 panels — Total Budget (smooth wave chart), Expense Trend (vertical column/bar chart across months), All Expenses By Category (horizontal progress bars)
- Bottom section: `Expenses Vs Budget` chart + `Expenses Vs Budget Table`
- Dark navy dashboard card layout

## Requirements
1. Placement: main Dashboard page front view; preserve navigation shell, auth/login, other routes/pages.
2. Live data: wire counters, rings/bars, charts, table to real backend data via app.py endpoints + periodic AJAX refresh.
3. Live status indicator + refresh control; `Print` and `General Settings` work without errors.
4. Animations: staggered card fade/slide-in, animated count-ups, animated SVG rings/bars, smooth chart transitions, respects `prefers-reduced-motion`.
5. Verify no console/template/backend errors; git status; commit (excluding .env/ignored DB/temp); push to origin; summarize.

## Constraints / Notes
- app.py uses Python 3.15.2 f-strings: the `overview` content_area (line ~1970) is a REGULAR triple-quoted string (NOT f-string) → single `{` `}` OK in HTML/CSS/JS there.
- BUT other tabs (users ~2662) are f-strings — don't touch unless needed.
- Chart.js loaded at line 713 (CDN); SweetAlert2 line 714.
- BASE_TEMPLATE at line 706 provides `.metrics-grid`, `.metric-card`, `.panel`, table styles.
- Dashboard default tab = 'overview' (line 1792). Route `/dashboard` line 1782.
- Available data in dashboard(): employees (balance, used, created_date), requisitions (status, created_date, amount?), total_balance, total_used, total_employees, total_requisitions, approved_requisitions.
- Must NOT break existing compilation. Verify with py_compile before/after.
- Temp helper .py files should be cleaned up before commit.

## Relevant Files
- `E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py`: primary target
- `E:\My Data Base My Work\OPS Nexus-project\OpsNexus\fu_infotech.db`: SQLite DB

## Status (Dec 18 2026) — COMPLETED ✅
- Origin/main already contained the complete live animated dashboard UI in `app.py` (overview tab at line ~3181 with dashboard-header, kpi-grid, charts-grid, evb-section)
- API endpoints `/api/dashboard/kpi` and `/api/dashboard/expenses_vs_budget` existed but had `datetime.now()` bugs (missing import aliases)
- **Fixed**: Replaced `datetime.now()` → `_DT.now()` and `timedelta` → `_TD` in both endpoints (4 occurrences)
- `python -m py_compile app.py` → PY_COMPILE_OK
- Flask test client smoke test PASSED:
  - POST / login → 302 /dashboard
  - GET /dashboard → 200, all markers present (kpi-grid, dashboard-header, Expense Trend, liveIndicator, evbChart, General Settings)
  - GET /api/dashboard/kpi → 200 correct schema (total_members, active_members, new_members, inactive_members, total_budget, total_expenses, expense_trend, expense_months, categories, timestamp)
  - GET /api/dashboard/expenses_vs_budget → 200 correct schema (total_budget, categories, monthly, timestamp)
- Temp helper .py files cleaned up
- Staged: app.py (datetime fix), workflow_state.md (this update)
- Ready to push to origin main

## Earlier Pending (unapplied)
- Task 1: clean up page header banners on 5 sections (`All Members List`, `Office Requisition`, `Users`, `Settings`, `Report`, not Dashboard)
- Task 2: fix stuck confirmation/alert modal `OK` dismiss bug
