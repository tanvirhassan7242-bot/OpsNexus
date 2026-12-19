#!/usr/bin/env python3
with open('E:\\My Data Base My Work\\OPS Nexus-project\\app.py', 'r') as f:
    lines = f.readlines()

# Find line 2027 and count ''' from there
depth = 0
found_start = False
close_line = None

for i in range(2026, len(lines)):  # 0-indexed, so line 2027 is index 2026
    line = lines[i]
    q = line.count("'''")
    if not found_start:
        if 'content_area = ''' in line:
            found_start = True
            depth += 1  # opening
            print("Line %d: Found start, depth=%d" % (i+1, depth))
            continue
    else:
        depth += q
        print("Line %d: depth=%d, q=%d, stripped=%s" % (i+1, depth, q, line.strip()[:60]))
        if depth <= 0:
            close_line = i + 1  # 1-indexed
            print("\nCLOSING found at line %d" % close_line)
            break

if close_line:
    print("\nNext line (should be elif tab):")
    if close_line < len(lines):
        print("Line %d: %s" % (close_line+1, lines[close_line][:80]))