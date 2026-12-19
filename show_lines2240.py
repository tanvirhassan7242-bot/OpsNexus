#!/usr/bin/env python3
with open('E:\\My Data Base My Work\\OPS Nexus-project\\app.py', 'r') as f:
    lines = f.readlines()

# Show lines around 2240
for i in range(2235, min(2250, len(lines))):
    print(f"Line {i+1}: {lines[i][:120]}")