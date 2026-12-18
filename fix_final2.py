#!/usr/bin/env python
import re

with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    content = f.read()

# 1. Replace the dailyUsage line's single } with }}
old1 = "document.getElementById('dailyUsage').textContent = '0 / ' + (d.daily_limit||5);}"
new1 = "document.getElementById('dailyUsage').textContent = '0 / ' + (d.daily_limit||5);}}"
content = content.replace(old1, new1, 1)
print("Replaced 1: dailyUsage line } -> }}")

# 2. Replace the first }) with }})
old2 = "});"
new2 = "}});"
content = content.replace(old2, new2, 1)
print("Replaced 2: first }) -> }})")

# 3. Check if there are other single } that need doubling
# Let me compile and see
import py_compile
try:
    py_compile.compile(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', doraise=True)
    print("\nCompilation SUCCESSFUL!")
except py_compile.PyCompileError as e:
    print("\nCompilation FAILED:")
    print(e)
    # Show the error line
    m = re.search(r'line (\d+)', e.args[0] if e.args else '')
    if m:
        print("Error at line: " + m.group(1))
        lines = content.split('\n')
        if int(m.group(1)) - 1 < len(lines):
            print("Problem line: " + lines[int(m.group(1))-1][:100])

with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', 'w') as f:
    f.write(content)
