import py_compile
import os

# Test the exact line 2756 from app.py - the version after previous fix attempt
with open('test_problem.py', 'w') as f:
    # This is the line that currently exists after the previous fix
    f.write("            document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}});\n")

try:
    py_compile.compile('test_problem.py', doraise=True)
    print('Test A: PASS - double braces with triple closing })}');')
except py_compile.PyCompileError as e:
    print(f'Test A: FAIL - {e}')

# Try the original version before any fix
with open('test_problem2.py', 'w') as f:
    f.write("            document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();});\n")

try:
    py_compile.compile('test_problem2.py', doraise=True)
    print('Test B: PASS - single ) after closeEditUser()')
except py_compile.PyCompileError as e:
    print(f'Test B: FAIL - {e}')

# Try with single braces (no doubling at all)
with open('test_problem3.py', 'w') as f:
    f.write("            document.addEventListener('keydown',function(e){if(e.key==='Escape'){closeUserModal();closeEditUser();}});\n")

try:
    py_compile.compile('test_problem3.py', doraise=True)
    print('Test C: PASS - single braces (no doubling)')
except py_compile.PyCompileError as e:
    print(f'Test C: FAIL - {e}')

# Clean up
for f in ['test_problem.py', 'test_problem2.py', 'test_problem3.py']:
    if os.path.exists(f):
        os.unlink(f)