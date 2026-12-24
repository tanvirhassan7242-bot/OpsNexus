"""Test Flask app routes with test client - proper login flow."""
import sys
import os
import importlib
import traceback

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

importlib.invalidate_caches()
spec = importlib.util.spec_from_file_location("app", os.path.join('E:\My Data Base My Work\OPS Nexus-project', 'app.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

if hasattr(module, 'app'):
    app = module.app
    app.config['PROPAGATE_EXCEPTIONS'] = True
    
    with app.test_client() as client:
        print("=" * 60)
        print("TESTING LOCAL MODE (no VERCEL)")
        print("=" * 60)
        
        print("\n--- Testing GET / ---")
        try:
            resp = client.get('/', follow_redirects=False)
            print(f"  GET / status: {resp.status_code} (OK: {resp.status_code == 200})")
        except Exception as e:
            print(f"  ✗ GET / failed: {e}")
            traceback.print_exc()
        
        print("\n--- Testing POST /login with correct credentials ---")
        try:
            # Use the default ADMIN_IDENTIFIER (email) and ADMIN_PASSWORD
            resp = client.post('/login', data={
                'identifier': 'tanvir.hassan7242@gmail.com', 
                'password': 'T@nv1r#2022'
            }, follow_redirects=False)
            print(f"  POST /login status: {resp.status_code}")
            if resp.status_code == 302:
                print("  ✓ Login successful - redirect received")
                # Follow redirect to dashboard
                resp = client.get('/dashboard', follow_redirects=False)
                print(f"  After redirect GET /dashboard status: {resp.status_code}")
            elif resp.status_code == 200:
                print("  ✓ Login page re-rendered (likely invalid password)")
            else:
                print(f"  ? Status: {resp.status_code}")
        except Exception as e:
            print(f"  ✗ POST /login failed: {e}")
            traceback.print_exc()
        
        # Try login with proper approach - get the login page first
        print("\n--- Testing full login flow ---")
        try:
            # Get the login page
            resp = client.get('/')
            print(f"  GET / status: {resp.status_code}")
            if resp.status_code == 200:
                # Now try login with correct credentials
                resp = client.post('/login', data={
                    'identifier': 'tanvir.hassan7242@gmail.com', 
                    'password': 'T@nv1r#2022'
                }, follow_redirects=False)
                print(f"  POST /login status: {resp.status_code}")
                print(f"  POST /login location: {resp.location if hasattr(resp, 'location') else 'N/A'}")
                if resp.status_code == 302:
                    print("  ✓ Login successful - redirect received")
        except Exception as e:
            print(f"  ✗ Full login flow failed: {e}")
            traceback.print_exc()
        
        print("\n--- Testing GET /dashboard (after login) ---")
        try:
            # The dashboard requires login, so let's test with follow_redirects
            resp = client.get('/dashboard', follow_redirects=True)
            print(f"  GET /dashboard status: {resp.status_code} (OK: {resp.status_code == 200})")
            if resp.status_code == 200:
                print("  ✓ Dashboard loaded successfully")
                # Check if it contains expected content
                if 'dashboard' in resp.get_data(as_text=True).lower():
                    print("  ✓ Dashboard content found")
        except Exception as e:
            print(f"  ✗ GET /dashboard failed: {e}")
            traceback.print_exc()
        
        print("\n--- Testing GET /api/dashboard_stats ---")
        try:
            resp = client.get('/api/dashboard_stats', follow_redirects=True)
            print(f"  GET /api/dashboard_stats status: {resp.status_code}")
            if resp.status_code == 200:
                data = resp.get_data(as_text=True)
                print(f"  Response: {data[:300]}")
                print("  ✓ Dashboard stats API worked")
            elif resp.status_code == 401:
                print("  401 - not logged in")
            else:
                print(f"  ? Status: {resp.status_code}")
        except Exception as e:
            print(f"  ✗ GET /api/dashboard_stats failed: {e}")
            traceback.print_exc()
    
    # Now test with VERCEL=1
    print("\n" + "=" * 60)
    print("TESTING VERCEL=1 FRESH DB MODE")
    print("=" * 60)
    
    # Reset modules
    importlib.invalidate_caches()
    if 'app' in sys.modules:
        del sys.modules['app']
    
    os.environ['VERCEL'] = '1'
    os.environ.pop('VERCEL_ENV', None)
    
    spec = importlib.util.spec_from_file_location("app", os.path.join('E:\My Data Base My Work\OPS Nexus-project', 'app.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    
    if hasattr(module, 'app'):
        app = module.app
        app.config['PROPAGATE_EXCEPTIONS'] = True
        
        # On Vercel, DB_NAME should be /tmp/fu_infotech.db
        if hasattr(module, 'DB_NAME'):
            print(f"  DB_NAME = {module.DB_NAME}")
        
        with app.test_client() as client:
            print("\n--- Testing GET / ---")
            try:
                resp = client.get('/', follow_redirects=False)
                print(f"  GET / status: {resp.status_code} (OK: {resp.status_code == 200})")
            except Exception as e:
                print(f"  ✗ GET / failed: {e}")
                traceback.print_exc()
            
            print("\n--- Testing POST /login ---")
            try:
                resp = client.post('/login', data={
                    'identifier': 'tanvir.hassan7242@gmail.com', 
                    'password': 'T@nv1r#2022'
                }, follow_redirects=False)
                print(f"  POST /login status: {resp.status_code}")
                if resp.status_code == 302:
                    print("  ✓ Login successful - redirect received")
                    # Follow redirect
                    resp = client.get('/', follow_redirects=False)
                    print(f"  After redirect GET / status: {resp.status_code}")
                elif resp.status_code == 200:
                    print("  ✓ Login page re-rendered")
                else:
                    print(f"  ? Status: {resp.status_code}")
            except Exception as e:
                print(f"  ✗ POST /login failed: {e}")
                traceback.print_exc()
            
            print("\n--- Testing GET /dashboard ---")
            try:
                resp = client.get('/dashboard', follow_redirects=True)
                print(f"  GET /dashboard status: {resp.status_code} (OK: {resp.status_code == 200})")
                if resp.status_code == 200:
                    print("  ✓ Dashboard loaded successfully")
            except Exception as e:
                print(f"  ✗ GET /dashboard failed: {e}")
                traceback.print_exc()
            
            print("\n--- Testing GET /api/dashboard_stats ---")
            try:
                resp = client.get('/api/dashboard_stats', follow_redirects=True)
                print(f"  GET /api/dashboard_stats status: {resp.status_code}")
                if resp.status_code == 200:
                    data = resp.get_data(as_text=True)
                    print(f"  Response: {data[:300]}")
                    print("  ✓ Dashboard stats API worked")
                elif resp.status_code == 401:
                    print("  401 - not logged in")
                else:
                    print(f"  ? Status: {resp.status_code}")
            except Exception as e:
                print(f"  ✗ GET /api/dashboard_stats failed: {e}")
                traceback.print_exc()
    
    # Clean up env
    os.environ.pop('VERCEL', None)

print("\n" + "=" * 60)
print("TEST COMPLETE")
print("=" * 60)