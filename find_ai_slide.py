#!/usr/bin/env python3
with open('E:\\My Data Base My Work\\OPS Nexus-project\\app.py', 'r') as f:
    lines = f.readlines()

# Find all 'ai_slide' occurrences
for i in range(len(lines)):
    if 'ai_slide' in lines[i]:
        print(f"Line {i+1}: {lines[i][:120]}")