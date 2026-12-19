#!/usr/bin/env python
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py.bak', 'r') as f:
    lines = f.readlines()

# Search for 'elif tab == 'employees'' in the backup
for i in range(len(lines)):
    if "elif tab == 'employees'" in lines[i]:
        start = max(0, i-3)
        end = min(len(lines), i+5)
        print(f'=== Lines {start+1} to {end} ===')
        for j in range(start, end):
            indent = len(lines[j]) - len(lines[j].lstrip())
            print(f'{j+1}: {indent} spaces: {lines[j][:150]}')
        print()