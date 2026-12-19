#!/usr/bin/env python3
with open('E:\\My Data Base My Work\\OPS Nexus-project\\app.py', 'r') as f:
    lines = f.readlines()

# Show lines around 2030-2040
for i in range(2028, 2045):
    if i < len(lines):
        print(f"Line {i+1}: {lines[i][:120]}")