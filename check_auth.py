#!/usr/bin/env python
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    lines = f.readlines()

# Look for auth-related patterns
import re
for i, line in enumerate(lines):
    if 'logged_in' in line or 'login_required' in line or 'before_request' in line:
        stripped = line.strip()
        print(f'{i+1}: {stripped[:150]}')