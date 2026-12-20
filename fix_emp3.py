#!/usr/bin/env python
import sys

sys.path.insert(0, r'E:\My Data Base My Work\OPS Nexus-project')

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    data = f.read()

# The old block - the employees elif with empty emp_rows
# Using simple string match
old = """    elif tab == 'employees':
            emp_rows = ''''''

# Build new block - write to temp file first to avoid shell quoting issues
new_block = """    elif tab == 'employees':
        emp_rows = '''''
        if len(employees) == 0:
            emp_rows = '<tr><td colspan="5" style="text-align: center; color: #64748b;">No employees found.</td></tr>'
        else:
            serial = 1
            for emp in employees:
                emp_rows += '<tr><td style="width: 30%;">' + esc(emp['name'] if isinstance(emp, dict) else str(emp)) + '</td><td style="width: 25%;"></td><td style="width: 20%;"></td><td style="width: 15%;"></td><td style="width: 10%;"></td></tr>'
        '''

# Try replacement
if old in data:
    data = data.replace(old, new_block)
    with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w') as f:
        f.write(data)
    print('SUCCESS: Fixed employees block - added loop over employees list')
    # Verify
    with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
        c = f.read()
    if 'for emp in employees:' in c and 'No employees found.' in c:
        print('Verification: employees loop and empty state confirmed')
else:
    print('FAIL: old string not found')
    # Show what's around line 2131
    lines = data.split('\n')
    for i in range(2129, 2135):
        if i < len(lines):
            print(f"Line {i+1}: {repr(lines[i][:60])}")