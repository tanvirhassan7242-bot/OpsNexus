import py_compile
import os

# The key insight: py_compile in Python 3.12+ treats { at certain positions 
# as f-string start. But if { is not at the start of an expression, it might be OK.
# The issue is specifically when { appears right after '(' or in certain contexts.

# Test 1: The problematic line from app.py line 2756
# Current: document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}});}
# This has double {{ which should be OK, but the single } before ) is the problem

# Test A: Just the inner JS part as a string
with open('ta.py', 'w') as f:
    f.write("x = '{{if(e.key===\\'Escape\\'){{closeUserModal();closeEditUser();}}}}';")
try:
    py_compile.compile('ta.py', doraise=True)
    print('TEST A: PASS - double braces in string assignment')
except py_compile.PyCompileError as e:
    print(f'TEST A: FAIL - {e}')

# Test B: The full line with proper structure
# JavaScript: document.addEventListener('keydown',function(e){if(e.key==='Escape'){closeUserModal();closeEditUser();}})
# Python source needs to escape the JS braces
with open('tb.py', 'w') as f:
    # Try: keep outer () as-is, double inner {} 
    f.write("document.addEventListener('keydown',function(e){if(e.key==='Escape'){closeUserModal();closeEditUser();}});")
try:
    py_compile.compile('tb.py', doraise=True)
    print('TEST B: PASS - single braces (no f-string issue)')
except py_compile.PyCompileError as e:
    print(f'TEST B: FAIL - {e}')

# Test C: With doubled braces
with open('tc.py', 'w') as f:
    # Double the JS braces: { -> {{ and } -> }}
    f.write("document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}});")
try:
    py_compile.compile('tc.py', doraise=True)
    print('TEST C: PASS - double open braces')
except py_compile.PyCompileError as e:
    print(f'TEST C: FAIL - {e}')

# Test D: The exact current line from app.py
with open('td.py', 'w') as f:
    f.write("document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}});")
try:
    py_compile.compile('td.py', doraise=True)
    print('TEST D: PASS - current line doubled')
except py_compile.PyCompileError as e:
    print(f'TEST D: FAIL - {e}')

import os
for f in ['ta.py', 'tb.py', 'tc.py', 'td.py']:
    if os.path.exists(f):
        os.unlink(f)