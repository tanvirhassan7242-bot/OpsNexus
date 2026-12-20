with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    data = f.read()

# The exact old string - line 2132 has emp_rows = '''''' (5 single quotes)
old = "            emp_rows = ''''''"

# New block - with proper employee rendering
new = """            emp_rows = '''''
        if len(employees) == 0:
            emp_rows = '<tr><td colspan="5" style="text-align: center; color: #64748b;">No employees found.</td></tr>'
        else:
            serial = 1
            for emp in employees:
                emp_rows += '<tr><td style="width: 30%;">' + esc(emp['name'] if isinstance(emp, dict) else str(emp)) + '</td><td style="width: 25%;"></td><td style="width: 20%;"></td><td style="width: 15%;"></td><td style="width: 10%;"></td></tr>'
        '''"""

print(f"Old string: {repr(old)}")
print(f"Old in data: {old in data}")

# Replace only the emp_rows line within the employees elif block
# We need to find the broader context
old_full = "    elif tab == 'employees':\n            emp_rows = ''''''"

new_full = """    elif tab == 'employees':
        emp_rows = '''''
        if len(employees) == 0:
            emp_rows = '<tr><td colspan="5" style="text-align: center; color: #64748b;">No employees found.</td></tr>'
        else:
            serial = 1
            for emp in employees:
                emp_rows += '<tr><td style="width: 30%;">' + esc(emp['name'] if isinstance(emp, dict) else str(emp)) + '</td><td style="width: 25%;"></td><td style="width: 20%;"></td><td style="width: 15%;"></td><td style="width: 10%;"></td></tr>'
        '''

print(f"Old full in data: {old_full in data}")

if old_full in data:
    data = data.replace(old_full, new_full)
    with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
        f.write(data)
    print('SUCCESS: Fixed employees block - added loop over employees list')
    
    # Verify
    with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
        c = f.read()
    if 'for emp in employees:' in c:
        print('CONFIRMED: employees loop present')
    if 'No employees found.' in c:
        print('CONFIRMED: empty state present')
else:
    print('FAIL: old full string not found')
    # Debug: show exact lines
    lines = data.split('\n')
    for i in range(2129, 2136):
        if i < len(lines):
            print(f"Line {i+1}: {repr(lines[i][:80])}")