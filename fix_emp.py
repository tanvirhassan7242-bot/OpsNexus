#!/usr/bin/env python
import sys
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    data = f.read()

# The old block - the employees elif with empty emp_rows
old = """    elif tab == 'employees':
            emp_rows = '''''"""

# The new block - with proper employee rendering
new = """    elif tab == 'employees':
        emp_rows = '''''
        if len(employees) == 0:
            emp_rows = '<tr><td colspan="5" style="text-align: center; color: #64748b;">No employees found.</td></tr>'
        else:
            serial = 1
            for emp in employees:
                emp_rows += '<tr>'
                emp_rows += '<td style="width: 30%;">' + esc(emp['name'] if isinstance(emp, dict) else str(emp)) + '</td>'
                emp_rows += '<td style="width: 25%;"></td>'
                emp_rows += '<td style="width: 20%;"></td>'
                emp_rows += '<td style="width: 15%;"></td>'
                emp_rows += '<td style="width: 10%;"></td>'
                emp_rows += '</tr>'
        '''

if old in data:
    data = data.replace(old, new)
    with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w') as f:
        f.write(data)
    print("SUCCESS: Fixed employees block")
else:
    print("FAIL: old string not found")
    # Debug
    lines = data.split('\n')
    for i in range(2130, 2135):
        if i < len(lines):
            print(f"Line {i+1}: {repr(lines[i][:60])}")