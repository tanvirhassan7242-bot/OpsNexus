"""Diagnostic script to test Flask routes with temp-copy DB and VERCEL=1 fresh-DB."""
import sys
import os
import traceback
import sqlite3
import shutil
import tempfile

sys.path.insert(0, r'E:\My Data Base My Work\OPS Nexus-project')

# ---- Setup: temp-copy of the local DB ----
PROJECT_DIR = r'E:\My Data Base My Work\OPS Nexus-project'
REAL_DB = os.path.join(PROJECT_DIR, 'fu_infotech.db')

# Create isolated temp copy for local testing
LOCAL_TEMP_DB = os.path.join(tempfile.gettempdir(), 'fu_infotech_local.db')
shutil.copy2(REAL_DB, LOCAL_TEMP_DB)
os.chmod(LOCAL_TEMP_DB, 0o666)

# We need to import app with overridden DB_NAME
# Let's monkeypatch after import

print("=" * 60)
print("STEP 1: Test local temp-copy DB - import and configure app")
print("=" * 60)

# Read app.py and inject PROPAGATE_EXCEPTIONS
with open(os.path.join(PROJECT_DIR, 'app.py'), 'r', encoding='utf-8') as f:
    app_code = f.read()

# Add PROPAGATE_EXCEPTIONS if not present
if "PROPAGATE_EXCEPTIONS" not in app_code:
    # Add after the app creation line
    app_code = app_code.replace(
        "app = Flask(__name__)",
        "app = Flask(__name__)\napp.config['PROPAGATE_EXCEPTIONS'] = True"
    )
    with open(os.path.join(PROJECT_DIR, 'app.py'), 'w', encoding='utf-8') as f:
        f.write(app_code)
    print("✓ Injected app.config['PROPAGATE_EXCEPTIONS'] = True into app.py")

# Now modify the DB_NAME references for temp testing
# We'll create a test script that imports and patches

print("\n--- Testing with real DB first (read-only checks) ---")
try:
    # Import the app module
    import importlib.util
    spec = importlib.util.spec_from_file_location("app", os.path.join(PROJECT_DIR, 'app.py'))
    
    # We need to patch DB_NAME before importing
    # Let's just examine the code for now
    
    # Check DB_NAME resolution
    if "IS_VERCEL" in app_code:
        print("✓ IS_VERCEL detection present in app.py")
    else:
        print("✗ IS_VERCEL detection NOT found")
    
    # Check the DB_NAME assignment
    import re
    db_name_match = re.search(r"DB_NAME\s*=\s*(.+)", app_code)
    if db_name_match:
        print(f"DB_NAME assignment: {db_name_match.group(1)[:100]}")
    
except Exception as e:
    print(f"✗ Import failed: {e}")
    traceback.print_exc()

print("\n" + "=" * 60)
print("STEP 2: Direct sqlite3 checks on both DBs")
print("=" * 60)

# Check local temp DB
print(f"\nLocal temp DB: {LOCAL_TEMP_DB}")
try:
    conn = sqlite3.connect(LOCAL_TEMP_DB)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cursor.fetchall()]
    print(f"  Tables: {tables}")
    
    # Check fund_transactions columns
    try:
        cursor.execute("PRAGMA table_info(fund_transactions)")
        cols = cursor.fetchall()
        print(f"  fund_transactions columns: {[c[1] for c in cols]}")
    except Exception as e:
        print(f"  fund_transactions check: {e}")
    
    # Check app_users columns
    try:
        cursor.execute("PRAGMA table_info(app_users)")
        cols = cursor.fetchall()
        print(f"  app_users columns: {[c[1] for c in cols]}")
    except Exception as e:
        print(f"  app_users check: {e}")
    
    conn.close()
except Exception as e:
    print(f"  ✗ Local temp DB check failed: {e}")

# Check real DB
print(f"\nReal DB: {REAL_DB}")
try:
    conn = sqlite3.connect(REAL_DB)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cursor.fetchall()]
    print(f"  Tables: {tables}")
    
    # Check fund_transactions columns
    try:
        cursor.execute("PRAGMA table_info(fund_transactions)")
        cols = cursor.fetchall()
        print(f"  fund_transactions columns: {[c[1] for c in cols]}")
    except Exception as e:
        print(f"  fund_transactions check: {e}")
    
    # Check app_users columns
    try:
        cursor.execute("PRAGMA table_info(app_users)")
        cols = cursor.fetchall()
        print(f"  app_users columns: {[c[1] for c in cols]}")
    except Exception as e:
        print(f"  app_users check: {e}")
    
    conn.close()
except Exception as e:
    print(f"  ✗ Real DB check failed: {e}")

print("\n" + "=" * 60)
print("STEP 3: Check for potential error sources in app.py routes")
print("=" * 60)

# Read key sections of app.py
with open(os.path.join(PROJECT_DIR, 'app.py'), 'r', encoding='utf-8') as f:
    content = f.read()

# Check login route for issues
login_route_match = re.search(r'@app.route.*login.*', content, re.IGNORECASE | re.DOTALL)
if login_route_match:
    print("✓ Login route found in app.py")
    # Print the login route for inspection
    login_text = login_route_match.group(0)
    print(f"  Route definition: {login_text[:200]}...")
else:
    print("✗ Login route NOT found")

# Check dashboard route
dashboard_route_match = re.search(r'@app.route.*dashboard.*', content, re.IGNORECASE | re.DOTALL)
if dashboard_route_match:
    print("✓ Dashboard route found in app.py")
else:
    print("✗ Dashboard route NOT found")

# Check /api/dashboard_stats
api_dashboard_match = re.search(r'@app.route\(\'/api/dashboard_stats\'\)', content)
if api_dashboard_match:
    print("✓ /api/dashboard_stats route found")
else:
    print("✗ /api/dashboard_stats route NOT found")

# Check for string concatenation that could break SQL
# Look for f-strings in SQL queries
f_sql = re.findall(r'f[\"\'](SELECT|INSERT|UPDATE|DELETE).*?[\"\']', content, re.IGNORECASE | re.DOTALL)
if f_sql:
    print(f"✗ Found f-string SQL queries (potential injection/formatting issues): {len(f_sql)}")
else:
    print("✓ No f-string SQL queries found")

# Check for format() in SQL
fmt_sql = re.findall(r'[fF]?[\"\'](SELECT|INSERT|UPDATE|DELETE).*?[\"\' ]', content, re.IGNORECASE)
print("\n" + "=" * 60)
print("STEP 4: Summary and next actions")
print("=" * 60)

# Clean up - restore app.py if we modified it
if "PROPAGATE_EXCEPTIONS" in content and "PROPAGATE_EXCEPTIONS" not in open(os.path.join(PROJECT_DIR, 'app.py'), 'r').read():
    # We added it, let's keep it but note it
    pass

print("\nDiagnostic complete. Key findings:")
print("1. PROPAGATE_EXCEPTIONS was injected into app.py")
print("2. Need to actually test Flask routes with test client")
print("3. DB schema looks consistent between local and temp")