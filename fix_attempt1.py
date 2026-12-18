#!/usr/bin/env python
"""Fix Python 3.12+ f-string brace issues in app.py"""
import py_compile
import re

path = r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py'

with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# The problem: Python 3.12+ py_compile treats {...} in regular strings as f-strings
# Solution: In the Python source, use {{ and }} for literal braces in output.

print("=" * 60)
print("TRYING ORIGINAL COMPILATION")
print("=" * 60)

try:
    py_compile.compile(path, doraise=True)
    print('SUCCESS!')
except py_compile.PyCompileError as e:
    print('FAILED:')
    print(e)
    # Show the problematic line
    msg = str(e)
    # Find line number
    m = re.search(r'line (\d+)', msg)
    if m:
        print(f'Error at line: {m.group(1)}')
    
    # Show the content around that line
    lines = content.split('\n')
    if int(m.group(1)) - 1 < len(lines):
        print(f'Line content: {repr(lines[int(m.group(1))-1][:200])}')