import sys
with open(r"E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py") as f:
    lines = f.readlines()
f.close()
for i in range(2099, 2120):
    if i < len(lines):
        print(f"{i+1}: {lines[i][:100]}")