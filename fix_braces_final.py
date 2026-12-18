#!/usr/bin/env python
import py_compile

with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    content = f.read()

# Fix 1: Line 2798 - change }}} to }}
print("Fix 1: Replace }}} with }} on line 2798 area")
# The exact text on that line is '                }}}'
content = content.replace('                }}}', '                }}', 1)
print("  Done")

# Fix 2: Fix the .catch line - double the { in Swal.fire
print("\nFix 2: Double { in Swal.fire in .catch line")
# Find the .catch line and replace {icon with {{icon
old_catch_start = ".catch(()=>Swal.fire({icon:'error',"
if old_catch_start in content:
    new_catch_start = ".catch(()=>Swal.fire({{icon:'error',"
    content = content.replace(old_catch_start, new_catch_start, 1)
    print("  Replaced .catch(()=>Swal.fire({icon:'error' with {{")
else:
    print("  Pattern not found, searching alternatives")
    # Search for the pattern
    import re
    matches = [(m.start(), m.group()) for m in re.finditer(r'\.catch\(\)=>Swal\.fire\(', content)]
    print(f"  Found {len(matches)} .catch lines")
    for pos, match in matches[:3]:
        print(f"    At {pos}: {match[:60]}")

# Fix 3: Check if there are other single } that need doubling
# Specifically, look for patterns like '});' that should be '}});'
print("\nFix 3: Check for other brace issues")
# The line 2801 has document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}}});
# This already has double braces, seems OK

# Check compilation
try:
    py_compile.compile(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', doraise=True)
    print("\nCompilation SUCCESSFUL!")
except py_compile.PyCompileError as e:
    print("\nCompilation FAILED:")
    print(e)
    # Show the error line number
    import re
    m = re.search(r'line (\d+)', e.args[0] if e.args else '')
    if m:
        print(f"Error at line: {m.group(1)}")
        lines = content.split('\n')
        if int(m.group(1)) - 1 < len(lines):
            print(f"Problem line: {lines[int(m.group(1))-1][:100]}")

with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', 'w') as f:
    f.write(content)

print("\nAll fixes applied and file saved.")
