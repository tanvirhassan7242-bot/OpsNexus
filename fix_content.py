#!/usr/bin/env python3
import sys

PATH = r"E:\My Data Base My Work\OPS Nexus-project\app.py"
with open(PATH, "r", encoding="utf-8") as f:
    content = f.read()

lines = content.split('\n')

# Fix line 2027 (index 2026) - add content_area = ''' prefix
# Current line 2027 is: <div style="display: flex; ...
# Should be: content_area = '''<div style="display: flex; ...

if len(lines) > 2026:
    lines[2026] = "content_area = '''" + lines[2026]
    print("Fixed line 2027 prefix")

# Find the closing triple quote - after the script block and before elif tab
# The script block starts after the KPI cards section
# Let's find </script> and the closing '''

for i in range(len(lines)):
    if lines[i].strip() == "'''":
        # Check if this is the right closing quote
        # It should be followed by a line with elif tab or similar
        if i + 1 < len(lines) and 'elif tab' in lines[i+1]:
            print("Found closing triple quote at line", i+1)
            # Make sure everything before this was properly wrapped
            # The content_area = ''' should have been opened at line 2028
            break

# Write the fixed content
with open(PATH, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))

print("Done fixing content_area wrapper")
sys.exit(0)