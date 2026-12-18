#!/usr/bin/env python
import re

path = r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# Find .then(d=>{{if(d.ok) patterns
pattern = r'\.then\(d=>\{\{if\(d\.ok\}\}'
matches = list(re.finditer(pattern, content))
print("Found %d .then(d=>{{if(d.ok) matches" % len(matches))
for m in matches[:3]:
    start = m.start()
    end = min(start+100, len(content))
    print("  At %d: %s" % (start, content[start:end][:80]))

# Also find the problematic single } patterns
print("\n--- Checking for single braces that need doubling ---")
# Look around the dailyUsage area
idx = content.find("dailyUsage")
if idx >= 0:
    # Get context
    start = max(0, idx - 50)
    end = min(len(content), idx + 200)
    print("DailyUsage context: %s" % content[start:end][:200])

# Look for the .catch line with #dc2626
pattern2 = r'\.catch\(\)=>Swal\.fire'
matches2 = list(re.finditer(pattern2, content))
print("\nFound %d .catch()=>Swal.fire matches" % len(matches2))
for m in matches2:
    start = m.start()
    end = min(start+150, len(content))
    print("  At %d: %s" % (start, content[start:end][:100]))

# Check for the specific problematic pattern
problem_pattern = "confirmButtonColor:#dc2626'});"
if problem_pattern in content:
    print("\nFound problematic pattern: confirmButtonColor:#dc2626'});')
    # Replace it
    new_pattern = "confirmButtonColor:#dc2626'}});"
    count = content.count(problem_pattern)
    print("  Found %d occurrences" % count)
    content = content.replace(problem_pattern, new_pattern, 1)
    print("  Replaced 1 occurrence")
    
    # Save the modified content
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("  Saved modified content")
else:
    print("\nProblematic pattern not found directly")
    # Try alternative
    problem_pattern2 = "#dc2626'})"
    if problem_pattern2 in content:
        print("Found alternative: #dc2626'})')
        new_pattern2 = "#dc2626}}});"
        content = content.replace(problem_pattern2, new_pattern2, 1)
        print("  Replaced alternative")
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        print("  Saved")
    else:
        print("Alternative not found either")

# Now try compilation
import py_compile
try:
    py_compile.compile(path, doraise=True)
    print("\nCompilation SUCCESSFUL!")
except py_compile.PyCompileError as e:
    print("\nCompilation FAILED:")
    print(e)
    # Show line number
    msg = str(e)
    # Extract line number
    import re as re2
    m = re2.search(r'line (\d+)', msg)
    if m:
        print("Error at line: %s" % m.group(1))