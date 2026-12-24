"""Test Flask app routes with test client."""
import sys
import os
import traceback

sys.path.insert(0, r'E:\My Data Base My Work\OPS Nexus-project')

# Read app.py and inject PROPAGATE_EXCEPTIONS
with open(os.path.join('E:\My Data Base My Work\OPS Nexus-project', 'app.py'), 'r', encoding='utf-8') as f:
    app_code = f.read()

if "PROPAGATE_EXCEPTIONS" not in app_code:
    app_code = app_code.replace(
        "app = Flask(__name__)",
        "app = Flask(__name__)\napp.config['PROPAGATE_EXCEPTIONS'] = True"
    )
    with open(os.path.join('E:\My Data Base My Work\OPS Nexus-project', 'app.py'), 'w', encoding='utf-8') as f:
        f.write(app_code)

# Now import and test
import importlib.util
spec = importlib.util.spec_from_file_location("app", os.path.join('E:\My Data Base My Work\OPS Nexus-project', 'app.py'))
module = importlib.util.module_from_spec(spec)

# We need to patch DB_NAME before execution - let's do it differently
# Read the file again and do text-based patching during import
# Actually, let's just modify the DB_NAME line in the code string

# The DB_NAME is determined at module level, so we need to inject IS_VERCEL logic or override it
# Let's try a different approach - run via subprocess with env vars

print("Testing approach: Run app.py with VERCEL env var")

# Test 1: Local mode (no VERCEL)
os.environ.pop('VERCEL', None)
os.environ.pop('VERCEL_ENV', None)

# Import fresh
if 'app' in sys.modules:
    del sys.modules['app']

spec = importlib.util.spec_from_file_location("app", os.path.join('E:\My Data Base My Work\OPS Nexus-project', 'app.py'))
module = importlib.util.module_from_spec(spec)

# Try to import and patch DB_NAME after
try:
    spec.loader.exec_module(module)
    print("✓ App imported successfully (local mode)")
    
    # Check what DB_NAME was resolved to
    if hasattr(module, 'DB_NAME'):
        print(f"  DB_NAME = {module.DB_NAME}")
    
    # Check IS_VERCEL
    if hasattr(module, 'IS_VERCEL'):
        print(f"  IS_VERCEL = {module.IS_VERCEL}")
    
    # Try creating test client
    from flask import Flask
    # We need the actual app object
    if hasattr(module, 'app'):
        app = module.app
        app.config['PROPAGATE_EXCEPTIONS'] = True
        
        with app.test_client() as client:
            print("\n--- Testing GET / ---")
            try:
                resp = client.get('/', follow_redirects=False)
                print(f"  GET / status: {resp.status_code}")
                print(f"  GET / location: {resp.location if hasattr(resp, 'location') else 'N/A'}")
            except Exception as e:
                print(f"  ✗ GET / failed: {e}")
                traceback.print_exc()
            
            print("\n--- Testing POST /login ---")
            try:
                resp = client.post('/login', data={'identifier': 'ADMIN-7242', 'password': 'test'}, follow_redirects=False)
                print(f"  POST /login status: {resp.status_code}")
            except Exception as e:
                print(f"  ✗ POST /login failed: {e}")
                traceback.print_exc()
            
            print("\n--- Testing GET /dashboard ---")
            try:
                resp = client.get('/dashboard', follow_redirects=False)
                print(f"  GET /dashboard status: {resp.status_code}")
            except Exception as e:
                print(f"  ✗ GET /dashboard failed: {e}")
                traceback.print_exc()
            
            print("\n--- Testing GET /api/dashboard_stats ---")
            try:
                resp = client.get('/api/dashboard_stats', follow_redirects=False)
                print(f"  GET /api/dashboard_stats status: {resp.status_code}")
            except Exception as e:
                print(f"  ✗ GET /api/dashboard_stats failed: {e}")
                traceback.print_exc()
    
    else:
        print("✗ No 'app' attribute in module")
        
except Exception as e:
    print(f"✗ Import/Execution failed: {e}")
    traceback.print_exc()