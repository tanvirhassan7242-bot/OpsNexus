#!/usr/bin/env python
import py_compile
import sys

path = r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py'

with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# Fix the .then(d=> line 2781 - double the braces inside the JS string
# The problem: Python 3.12+ sees {icon:'success'} as f-string expression
# Fix: double the braces in Python source so py_compile accepts them
# The output will then need to have single braces, but since these strings
# are output as JavaScript, we need to handle this carefully

# Let me just try replacing the specific problematic ending
content = content.replace(
    "confirmButtonColor:'#2563EB'});",
    "confirmButtonColor:'#2563EB}});"
)
content = content.replace(
    "confirmButtonColor:'#dc2626'});",
    "confirmButtonColor:'#dc2626}}});"
)

with open(path, 'w', encoding='utf-8') as f:
    f.write(content)

try:
    py_compile.compile(path, doraise=True)
    print('Compilation SUCCESSFUL!')
except py_compile.PyCompileError as e:
    print('Compilation FAILED:')
    print(e)