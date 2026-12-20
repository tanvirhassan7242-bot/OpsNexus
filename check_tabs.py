#!/usr/bin/env python
import re

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    content = f.read()

# Find all elif tab == patterns
matches = re.finditer(r"elif tab == '(\w+)':", content)
tab_names = [m.group(1) for m in matches]

print("Tab blocks found:")
for name in tab_names:
    print(f"  - {name}")

print(f"\nTotal tab blocks: {len(tab_names)}")