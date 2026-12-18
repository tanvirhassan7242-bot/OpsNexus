with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', 'r') as f:
    lines = f.readlines()

# Find all tab areas
for i, line in enumerate(lines):
    stripped = line.rstrip()
    if "elif tab ==" in stripped and ("employees" in stripped or "requisitions" in stripped or "users" in stripped or "settings" in stripped or "reports" in stripped):
        print(f'{i+1}: {stripped[:120]}')