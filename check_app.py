with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    content = f.read()
print(f'app.py length: {len(content)} chars')
# Check key elements
checks = [
    "elif tab == 'employees'",
    "elif tab == 'requisitions'",
    "No employees found.",
    'All Members List',
    "elif tab == 'users'",
    "elif tab == 'access'",
]
for c in checks:
    present = c in content
    status = "PRESENT" if present else "MISSING"
    print(f"  {c}: {status}")