#!/usr/bin/env python
with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    lines = f.readlines()

print("=== Brace analysis ===\n")
for i in range(2790, 2815):
    if i < len(lines):
        line = lines[i]
        stripped = line.rstrip()
        # Count open and close braces
        open_b = stripped.count('{')
        close_b = stripped.count('}')
        # Check if ends with problematic patterns
        ends_single = stripped.endswith('}') and not stripped.endswith('}}')
        ends_double = stripped.endswith('}}') and not stripped.endswith('}}}')
        print(f'{i+1}: open={open_b} close={close_b} ends_single={ends_single} ends_double={ends_double} | {stripped[:70]}')
