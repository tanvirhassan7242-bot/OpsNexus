#!/usr/bin/env python3
import re

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    lines = f.readlines()

# Find lines with delete_msg in redirect URLs
for i in range(len(lines)):
    line = lines[i].strip()
    if 'delete_msg' in line and 'f"' in line:
        print(f'{i+1}: {line[:200]}')
