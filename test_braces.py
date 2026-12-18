import py_compile
import os

# Test 1: Triple braces closing
with open('t1.py', 'w') as f:
    f.write("document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}});\n")

try:
    py_compile.compile('t1.py', doraise=True)
    print('Test 1: PASS - triple closing braces })}')
except py_compile.PyCompileError as e:
    print(f'Test 1: FAIL - {e}')

# Test 2: Original line without any fix (single brace before ))
with open('t2.py', 'w') as f:
    f.write("document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();});\n")

try:
    py_compile.compile('t2.py', doraise=True)
    print('Test 2: PASS - original (should not happen)')
except py_compile.PyCompileError as e:
    print(f'Test 2: FAIL (expected) - {e}')

# Test 3: Single braces (no doubling)
with open('t3.py', 'w') as f:
    f.write("document.addEventListener('keydown',function(e){if(e.key==='Escape'){closeUserModal();closeEditUser();}});\n")

try:
    py_compile.compile('t3.py', doraise=True)
    print('Test 3: PASS - single braces only')
except py_compile.PyCompileError as e:
    print(f'Test 3: FAIL - {e}')

# Test 4: Double open, single close
with open('t4.py', 'w') as f:
    f.write("document.addEventListener('keydown',function(e){{if(e.key==='Escape'){closeUserModal();closeEditUser();}});\n")

try:
    py_compile.compile('t4.py', doraise=True)
    print('Test 4: PASS - double open, single close')
except py_compile.PyCompileError as e:
    print(f'Test 4: FAIL - {e}')

# Cleanup
for f in ['t1.py', 't2.py', 't3.py', 't4.py']:
    if os.path.exists(f):
        os.unlink(f)