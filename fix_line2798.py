#!/usr/bin/env python
with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    content = f.read()

# The exact text on line 2798 (1-indexed) is:                })
# We need to change it to:                }})

# Find the pattern - it's the line after dailyUsage textContent
# Let me search for the specific pattern
old = "                })"
new = "                }}}"

# But we need to be careful - there might be multiple "                })"
# Let me check
count = content.count(old)
print(f"Found {count} occurrences of '                })'")

# Replace the first occurrence
if old in content:
    content = content.replace(old, new, 1)
    print("Replaced first occurrence")
else:
    print("Not found")

# Check compilation
import py_compile
try:
    py_compile.compile(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', doraise=True)
    print("\nCompilation SUCCESSFUL!")
except py_compile.PyCompileError as e:
    print("\nCompilation FAILED:")
    print(e)
    m = __import__('re').search(r'line (\d+)', e.args[0] if e.args else '')
    if m:
        print("Error at line: " + m.group(1))

with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', 'w') as f:
    f.write(content)
