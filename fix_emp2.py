#!/usr/bin/env python
import os
os.chdir(r'E:\My Data Base My Work\OPS Nexus-project')
with open('app.py', 'r') as f:
    data = f.read()

# The old block - the employees elif with empty emp_rows
old = """    elif tab == 'employees':
            emp_rows = ''''''

new = """    elif tab == 'employees':
        emp_rows = '''''
        if len(employees) == 0:
            emp_rows = '<tr><td colspan="5" style="text-align: center; color: #64748b;">No employees found.</td></tr>'
        else:
            serial = 1
            for emp in employees:
                emp_rows += '<tr><td style="width: 30%;">' + esc(emp['name'] if isinstance(emp, dict) else str(emp)) + '</td><td style="width: 25%;"></td><td style="width: 20%;"></td><td style="width: 15%;"></td><td style="width: 10%;"></td></tr>'
        '''

if old in data:
    data = data.replace(old, new)
    with open('app.py', 'w') as f:
        f.write(data)
    print('SUCCESS: Fixed employees block')
else:
    print('FAIL: old string not found')
    # Debug: show lines around 2131
    lines = data.split('\n')
    for i in range(2130, 2135):
        if i < len(lines):
            print(f"Line {i+1}: {repr(lines[i][:60])}")