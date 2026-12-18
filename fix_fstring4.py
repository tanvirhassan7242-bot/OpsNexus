#!/usr/bin/env python3
import re

with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    content = f.read()

# The exact old string (note: in the .py file, the JavaScript has single braces)
# We need to find and replace the problematic f-string section

# Look for the pattern .then(d=>{if(d.ok){Swal.fire
# and replace with properly escaped version

# Strategy: use regex to find the pattern and replace
# The JavaScript code has: .then(d=>{if(d.ok){Swal.fire({icon:'success',...}
# Python f-string needs: .then(d=>{{if(d.ok}}{{Swal.fire({{icon:'success',...)
# But then the inner {icon:...} also needs escaping.

# Actually, the simplest approach that works:
# Replace the entire .then( ... Swal.fire(...) section
# by doubling all opening { and closing } braces.

# Find the pattern
pattern = r'\.then\(d=>\{if\(d\.ok\)\{Swal\.fire\(\{\ icon:'super

# Let me just do a literal string search and replace
old = ".then(d=>{if(d.ok){Swal.fire({icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'});"

# The fix: double all braces
# { -> {{, } -> }}
# But we need to be careful: the JavaScript } at the end of Swal.fire(...) also needs escaping
# And the closing ) of .then() also needs to be handled

new = ".then(d=>{{if(d.ok}}{{Swal.fire({{icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'}});"

print("Looking for pattern in content...")
if old in content:
    print("Pattern found! Replacing...")
    content = content.replace(old, new)
    with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', 'w') as f:
        f.write(content)
    print("Replacement done!")
else:
    print("Pattern NOT found directly")
    # Try searching with regex
    matches = re.findall(r'\.then\(d=>\{if\(d\.ok\)\{Swal\.fire', content)
    print(f"Found {len(matches)} matches via regex")
    for m in matches[:3]:
        print("  ", m[:80])

# Now check if compilation works
import py_compile
try:
    py_compile.compile(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', doraise=True)
    print("\nCompilation SUCCESSFUL!")
except py_compile.PyCompileError as e:
    print("\nCompilation FAILED:")
    print(e)
