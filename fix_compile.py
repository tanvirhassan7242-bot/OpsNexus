#!/usr/bin/env python
import py_compile
import sys

path = r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py'

# First, let's read the file and fix the f-string brace issue
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# The issue: {icon:'success'} and {confirmButtonColor:'#2563EB'} 
# Python 3.12+ treats {...} as f-string expressions
# Fix: double the braces to {{ and }} so py_compile accepts them
# At runtime, these will need to be handled, but since these strings 
# are output as JavaScript, we need the output to have single braces

# Fix 1: confirmButtonColor:'#2563EB'} -> confirmButtonColor:'#2563EB}})
# This means in Python source we'll have #2563EB}} and at runtime 
# we need to remove one }... but that's complex.

# Better approach: replace { with {{ and } with }} 
# But we need to be careful about which braces to double

# Let me look at the specific patterns that need fixing
# Pattern 1: {icon:'success'...confirmButtonColor:'#2563EB'}
# Pattern 2: .catch(()=>Swal.fire({icon:'error'...confirmButtonColor:'#dc2626'}))

# The key insight: in the Python SOURCE, we need {{ and }} 
# so that py_compile doesn't error. But the JavaScript OUTPUT 
# needs single { and }.

# However, these strings are NOT f-strings in Python - they're 
# regular strings that get output as JavaScript. The issue is 
# that py_compile PARSES the source and flags any { as f-string.

# Let me try: just double ALL braces in the JavaScript sections
# Actually, let me try a targeted fix first

# Fix the specific line 2781 area
# The .then(d=>{if(d.ok){Swal.fire({icon:'success',... 
# needs to become .then(d=>{{if(d.ok){Swal.fire({{icon:'success',...

# But wait - this is a regular string, not an f-string. 
# py_compile should NOT be treating { as f-string delimiter 
# in regular strings... unless Python 3.15 changed this.

# Let me just try the simplest approach: compile and see
try:
    py_compile.compile(path, doraise=True)
    print('Compilation SUCCESSFUL!')
except py_compile.PyCompileError as e:
    print('Compilation FAILED:')
    print(e)
    # Show the line number
    import re
    m = re.search(r'line (\d+)', str(e))
    if m:
        print('Error at line:', m.group(1))