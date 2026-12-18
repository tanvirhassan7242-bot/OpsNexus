#!/usr/bin/env python
with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    content = f.read()

# The exact text to find
old = "document.getElementById('dailyUsage').textContent = '0 / ' + (d.daily_limit||5);}"

new = "document.getElementById('dailyUsage').textContent = '0 / ' + (d.daily_limit||5);}}"

print("Looking for old text...")
if old in content:
    content = content.replace(old, new)
    with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', 'w') as f:
        f.write(content)
    print('Replaced successfully')
else:
    print('Old text not found')
    # Show surrounding context
    import re
    matches = [(m.start(), m.group()) for m in re.finditer(r'dailyLimit\|{2}', content)]
    print(f"Found {len(matches)} matches for daily_limit||")

# Check compilation
import py_compile
try:
    py_compile.compile(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', doraise=True)
    print("\nCompilation SUCCESSFUL!")
except py_compile.PyCompileError as e:
    print("\nCompilation FAILED:")
    print(e)
