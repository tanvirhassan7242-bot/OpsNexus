"""Test Flask app with VERCEL=1 fresh-DB mode."""
import sys
import os
import importlib.util

sys.path.insert(0, r'E:\My Data Base My Work\OPS Nexus-project')

# Test with VERCEL=1
os.environ['VERCEL'] = '1'
os.environ.pop('VERCEL_ENV', None)

if 'app' in sys.modules:
    del sys.modules['app']

spec = importlib.util.spec_from_file_location("app", r'E:\My Data Base My Work\OPS Nexus-project\app.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

app = module.app
app.config['PROPAGATE_EXCEPTIONS'] = True

print(f"DB_NAME = {module.DB_NAME}")

with app.test_client() as client:
    # Test GET /
    resp = client.get('/', follow_redirects=False)
    print(f"GET / status: {resp.status_code} (OK: {resp.status_code == 200})")
    
    # Test POST /login
    resp = client.post('/', data={
        'identifier': 'tanvir.hassan7242@gmail.com', 
        'password': 'T@nv1r#2022'
    }, follow_redirects=False)
    print(f"POST /login status: {resp.status_code}, location: {resp.location}")
    
    if resp.status_code == 302:
        # Test /dashboard
        resp = client.get('/dashboard', follow_redirects=True)
        print(f"GET /dashboard status: {resp.status_code} (OK: {resp.status_code == 200})")
        
        # Test /api/dashboard_stats
        resp = client.get('/api/dashboard_stats', follow_redirects=True)
        print(f"GET /api/dashboard_stats status: {resp.status_code}")
        if resp.status_code == 200:
            data = resp.get_data(as_text=True)
            print(f"  Response: {data[:200]}")
    else:
        print("Login failed, status 200 means login page re-rendered")