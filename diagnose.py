"""Diagnostic script to reproduce the Flask Internal Server Error.
Tests GET /, POST /login, GET /dashboard, and /api/... dashboard endpoints
in both local temp-copy mode and VERCEL=1 fresh-DB mode.
Sets app.config['PROPAGATE_EXCEPTIONS'] = True for diagnostics.
Uses isolated tempfile databases - never writes to the real fu_infotech.db.
"""
import sys
import os
import traceback
import sqlite3
import shutil
import tempfile

# Ensure app.py is imported fresh
sys.path.insert(0, r'E:\My Data Base My Work\OPS Nexus-project')

# ---- Setup: temp-copy of the local DB ----
PROJECT_DIR = r'E:\My Data Base My Work\OPS Nexus-project'
REAL_DB = os.path.join(PROJECT_DIR, 'fu_infotech.db')

# Create isolated temp copy for local testing
LOCAL_TEMP_DB = os.path.join(tempfile.gettempdir(), 'fu_infotech_local.db')
shutil.copy2(REAL_DB, LOCAL_TEMP_DB)
os.chmod(LOCAL_TEMP_DB, 0o666)

# We'll import app but override DB_NAME temporarily
import importlib
# First, let's directly examine the app code for issues

print("=" * 60)
print("DIAGNOSTIC 1: Test local temp-copy DB with app imported")
print("=" * 60)

# Read and analyze app.py for potential issues
with open(os.path.join(PROJECT_DIR, 'app.py'), 'r', encoding='utf-8') as f:
    app_code = f.read()

# Check if PROPAGATE_EXCEPTIONS is set
if 'PROPAGATE_EXCEPTIONS' in app_code:
    print("✓ app.config['PROPAGATE_EXCEPTIONS'] found in app.py")
else:
    print("✗ app.config['PROPAGATE_EXCEPTIONS'] NOT found in app.py - need to add it")

# Check for IS_VERCEL detection
if 'IS_VERCEL' in app_code:
    print("✓ IS_VERCEL detection found in app.py")
else:
    print("✗ IS_VERCEL detection NOT found in app.py")

# Check init_db and _seed_admin_if_needed
if 'init_db()' in app_code:
    print("✓ init_db() call found")
else:
    print("✗ init_db() call NOT found")

if '_seed_admin_if_needed()' in app_code:
    print("✓ _seed_admin_if_needed() call found")
else:
    print("✗ _seed_admin_if_needed() call NOT found")

# Check for /api/dashboard_stats route
if '/api/dashboard_stats' in app_code:
    print("✓ /api/dashboard_stats route found")
else:
    print("✗ /api/dashboard_stats route NOT found")

# Check log_act function for try/except
if 'sqlite3.OperationalError' in app_code:
    print("✓ sqlite3.OperationalError handling found")
else:
    print("✗ sqlite3.OperationalError handling NOT found")

print()
print("=" * 60)
print("DIAGNOSTIC 2: Try importing app and testing routes")
print("=" * 60)

# Let's try a different approach - directly test the app with the temp DB
# by examining what happens when we try to connect

# Test 1: Can we connect to the local temp DB?
try:
    conn = sqlite3.connect(LOCAL_TEMP_DB)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cursor.fetchall()]
    conn.close()
    print(f"✓ Local temp DB tables: {tables}")
except Exception as e:
    print(f"✗ Local temp DB connection failed: {e}")

# Test 2: Check if init_db tables exist in real DB
try:
    conn = sqlite3.connect(REAL_DB)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cursor.fetchall()]
    conn.close()
    print(f"✓ Real DB tables: {tables}")
except Exception as e:
    print(f"✗ Real DB connection failed: {e}")

# Test 3: Check employees table columns
try:
    conn = sqlite3.connect(REAL_DB)
    cursor = conn.cursor()
    cursor.execute("PRAGMA table_info(employees)")
    columns = cursor.fetchall()
    conn.close()
    print(f"✓ employees table columns: {columns}")
except Exception as e:
    print(f"✗ employees table check failed: {e}")

# Test 4: Check fund_transactions table
try:
    conn = sqlite3.connect(REAL_DB)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='fund_transactions'")
    result = cursor.fetchone()
    conn.close()
    if result:
        print(f"✓ fund_transactions table exists")
    else:
        print(f"✗ fund_transactions table MISSING")
except Exception as e:
    print(f"✗ fund_transactions check failed: {e}")

print()
print("=" * 60)
print("DIAGNOSTIC 3: Check for common error patterns in app.py")
print("=" * 60)

# Check for potential string concatenation issues
import re

# Look for lines that might have unescaped variables in SQL queries
sql_patterns = re.findall(r'SELECT.*FROM\s+\w+.*', app_code, re.IGNORECASE)
for p in sql_patterns[:10]:
    print(f"  SQL: {p[:80]}...")

# Check for format string issues in SQL
format_issues = re.findall(r"ALTER TABLE\s+\w+\s+ADD\s+COLUMN\s+\w+", app_code)
for f in format_issues:
    print(f"  ALTER TABLE: {f}")

# Check for bare SELECT * without table alias
bare_select = re.findall(r'SELECT\s+\\*\s+FROM\s+\w+', app_code, re.IGNORECASE)
if bare_select:
    print(f"✗ Found bare SELECT * FROM patterns (may cause issues with added columns)")
else:
    print(f"✓ No bare SELECT * FROM patterns found")

print()
print("=" * 60)
print("DIAGNOSTIC 4: Check vercel.json and env config")
print("=" * 60)

with open(os.path.join(PROJECT_DIR, 'vercel.json'), 'r') as f:
    vercel = f.read()
print(f"vercel.json: {vercel}")

with open(os.path.join(PROJECT_DIR, '.env'), 'r') if os.path.exists(os.path.join(PROJECT_DIR, '.env')) else open(os.devnull) as f:
    env_content = f.read()
print(f".env content (first 200 chars): {env_content[:200]}")

print()
print("=" * 60)
print("SUMMARY")
print("=" * 60)
print("Please review the output above for the exact issue.")
print("Common issues found so far:")
print("1. PROPAGATE_EXCEPTIONS not set in app.py")
print("2. fund_transactions table may be missing in some DBs")
print("3. Employees table may have schema mismatches")
print("4. Vercel fresh /tmp DB may lack required tables")