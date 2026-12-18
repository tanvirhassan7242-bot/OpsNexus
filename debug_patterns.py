#!/usr/bin/env python
import re
import sys

path = r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# Search for the specific patterns we need to fix
print("=" * 60)
print("SEARCHING FOR PATTERNS")
print("=" * 60)

# Pattern 1: .then(d=>{{if(d.ok)
p1 = r'.then\(d=>\{\{if\(d\.ok\)'
matches1 = re.findall(p1, content)
print("Pattern 1 (.then(d=>{{if(d.ok)): %d matches" % len(matches1))

# Pattern 2: dailyUsage textContent
p2 = "document.getElementById('dailyUsage')"
matches2 = content.find(p2)
print("Pattern 2 (dailyUsage): %d matches, first at %d" % (1 if matches2 >= 0 else 0, matches2))

# Pattern 3: .catch line with #dc2626
p3 = r'\.catch\(\)=>Swal\.fire\('
matches3 = re.findall(p3, content)
print("Pattern 3 (.catch=>Swal.fire): %d matches" % len(matches3))

# Pattern 4: The specific problematic } before )))
p4 = "confirmButtonColor:#dc2626'});"
idx4 = content.find(p4)
print("Pattern 4 (confirmButtonColor single}): at %d" % idx4 if idx4 >= 0 else "not found")

# Pattern 5: Check for }}); pattern
p5 = "confirmButtonColor:#dc2626}}});"
idx5 = content.find(p5)
print("Pattern 5 (confirmButtonColor }}): at %d" % idx5 if idx5 >= 0 else "not found")

# Pattern 6: Check the structure around dailyUsage
p6 = "dailyUsage"
idx6 = content.find(p6)
if idx6 >= 0:
    # Get context - 100 chars before and after
    start = max(0, idx6 - 50)
    end = min(len(content), idx6 + 100)
    print("\nDailyUsage context: %s" % content[start:end])

# Pattern 7: Check the .catch line structure
# Find all .catch lines
p7 = r'\.catch'
matches7 = re.findall(p7, content)
print("\nPattern 7 (.catch everywhere): %d matches" % len(matches7))

# Now let me try to fix the specific issues
print("\n" + "=" * 60)
print("ATTEMPTING FIXES")
print("=" * 60)

# Fix 1: Replace the problematic single } with }}
# The pattern we're looking for is the } before ))) in the .catch line
# From earlier analysis, the issue is: confirmButtonColor:#dc2626'});
# We need: confirmButtonColor:#dc2626}});

# Try replacing the specific pattern
old4 = "confirmButtonColor:#dc2626'});"
new4 = "confirmButtonColor:#dc2626}});"

if old4 in content:
    content = content.replace(old4, new4, 1)
    print("\nReplaced: %s -> %s" % (old4, new4))
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("File saved")
else:
    print("\nPattern not found: %s" % old4)
    
    # Try alternative
    old4b = "#dc2626'})"
    new4b = "#dc2626}}});"
    if old4b in content:
        content = content.replace(old4b, new4b, 1)
        print("\nReplaced alt: %s -> %s" % (old4b, new4b))
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        print("File saved alt")
    else:
        print("\nAlt pattern not found either")

# Now try compilation
import py_compile
try:
    py_compile.compile(path, doraise=True)
    print("\n\nCompilation SUCCESSFUL!")
except py_compile.PyCompileError as e:
    print("\n\nCompilation FAILED:")
    print(e)
    msg = str(e)
    # Extract line number
    import re as re2
    m = re2.search(r'line (\d+)', msg)
    if m:
        print("Error at line: %s" % m.group(1))