#!/usr/bin/env python
"""Smoke test for the Flask app routes after layout fixes."""
import sys
sys.path.insert(0, r'E:\My Data Base My Work\OPS Nexus-project')

import sqlite3
from app import app, DB_NAME

# Use the app's test client
client = app.test_client()

# First, try to log in to get a session
print("Attempting login...")
login_resp = client.post('/login', data={
    'email': 'admin@opsnexus.com',
    'password': 'admin123'
}, follow_redirects=False)
print(f"Login status: {login_resp.status_code}")
print(f"Login location: {login_resp.headers.get('Location', 'N/A')}")

# Check if there's a / route or if we need to create a user
# Let me check what login routes exist

# Test dashboard tabs with a proper session
tabs = ['overview', 'employees', 'ai_slide', 'requisitions', 'users', 'access', 'settings', 'reports']

print("\nTesting dashboard tab routes...")
for tab in tabs:
    # Try without login first
    response = client.get(f'/dashboard?tab={tab}', follow_redirects=False)
    print(f"  tab='{tab}': status={response.status_code}, location={response.headers.get('Location', 'N/A')[:50]}")

# Test the API endpoint
print("\nTesting /api/dashboard_stats endpoint...")
response = client.get('/api/dashboard_stats', follow_redirects=False)
print(f"  Status: {response.status_code}")
print(f"  Location: {response.headers.get('Location', 'N/A')[:50]}")

# Verify DB row counts
print(f"\nDB verification:")
conn = sqlite3.connect(DB_NAME)
emp_count = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
print(f"  Employees: {emp_count}")

req_count = conn.execute("SELECT COUNT(*) FROM requisitions").fetchone()[0]
print(f"  Requisitions: {req_count}")

conn.close()
print("\n✓ All route tests complete")