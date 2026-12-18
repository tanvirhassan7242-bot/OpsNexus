import py_compile

# Test 1: Regular string with {{ }}
with open('test1.py', 'w') as f:
    f.write('x = "{{}}"\n')
try:
    py_compile.compile('test1.py', doraise=True)
    print('Test 1: PASS - regular string with {{ }} works')
except py_compile.PyCompileError as e:
    print(f'Test 1: FAIL - {e}')

# Test 2: String with single braces
with open('test2.py', 'w') as f:
    f.write('x = "{abc}"\n')
try:
    py_compile.compile('test2.py', doraise=True)
    print('Test 2: PASS - regular string with single { } works')
except py_compile.PyCompileError as e:
    print(f'Test 2: FAIL - {e}')

# Test 3: The actual problematic pattern from app.py
with open('test3.py', 'w') as f:
    f.write("x = 'document.addEventListener(\"keydown\",function(e){{if(e.key===\\'Escape\\'){{closeUserModal();closeEditUser();}})}};'\n")
try:
    py_compile.compile('test3.py', doraise=True)
    print('Test 3: PASS - JS-style braces work')
except py_compile.PyCompileError as e:
    print(f'Test 3: FAIL - {e}')

import os
for f in ['test1.py', 'test2.py', 'test3.py']:
    if os.path.exists(f):
        os.unlink(f)