#!/usr/bin/env python3
with open('E:\\My Data Base My Work\\OPS Nexus-project\\app.py', 'r') as f:
    lines = f.readlines()

# Find the first content_area = ''' at or after line 2027
start_idx = None
for i in range(len(lines)):
    if 'content_area = ''' in lines[i] and i >= 2026:
        start_idx = i
        print(f"First content_area = ''' at line {i+1}")
        break

if start_idx is None:
    print("Not found!")
    exit(1)

# Now track triple-quote depth from start_idx
depth = 0
# First, process the start line
first_line = lines[start_idx]
q = first_line.count("'''")
depth += q
print(f"After start line {start_idx+1}: depth={depth}, q={q}")

# Track all ''' occurrences and depth changes
for i in range(start_idx + 1, min(start_idx + 500, len(lines))):
    line = lines[i]
    q = line.count("'''")
    if q > 0:
        depth += q
        stripped = line.strip()
        print(f"Line {i+1}: q={q}, depth={depth}, stripped={stripped[:70]}")
        if depth <= 0:
            print(f"\nCLOSING ''' found at line {i+1} (depth is now {depth})")
            close_idx = i
            break
else:
    print(f"\nDid not find closing within {500} lines. Current depth: {depth}")
    # Show last few lines we checked
    for i in range(min(start_idx + 495, len(lines)), min(start_idx + 500, len(lines))):
        print(f"  Line {i+1}: {lines[i][:70]}")