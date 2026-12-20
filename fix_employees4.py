with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    data = f.read()

# The exact old string on line 2132: emp_rows = '''''' 
# This is 5 single quotes: '' followed by ''' = 5 quotes total
# We need to replace the emp_rows assignment within the employees elif block

# Construct the old string carefully
# Line: "            emp_rows = ''''''"
# That's 12 spaces + emp_rows = + 5 single quotes

# Let me just use a simple approach: find and replace specific portion
old_marker = "            emp_rows = ''''''"
new_marker = """            emp_rows = '''''
        if len(employees) == 0:
            emp_rows = '<tr><td colspan="5" style="text-align: center; color: #64748b;">No employees found.</td></tr>'
        else:
            serial = 1
            for emp in employees:
                emp_rows += '<tr><td style="width: 30%;">' + esc(emp['name'] if isinstance(emp, dict) else str(emp)) + '</td><td style="width: 25%;"></td><td style="width: 20%;"></td><td style="width: 15%;"></td><td style="width: 10%;"></td></tr>'
        '''

# Now find the broader context starting from "elif tab == 'employees':"
# We'll replace from "    elif tab == 'employees':" through the emp_rows line
old_block = "    elif tab == 'employees':\n            emp_rows = ''''''"
new_block = "    elif tab == 'employees':\n            emp_rows = '''''\n        if len(employees) == 0:\n            emp_rows = '<tr><td colspan=\"5\" style=\"text-align: center; color: #64748b;\">No employees found.</td></tr>'\n        else:\n            serial = 1\n            for emp in employees:\n                emp_rows += '<tr><td style=\"width: 30%;'>" + esc(emp['name'] if isinstance(emp, dict) else str(emp)) + '</td><td style="width: 25%;"></td><td style="width: 20%;"></td><td style="width: 15%;"></td><td style="width: 10%;"></td></tr>'\n        '''"

print(f"Looking for old_block in data...")
print(f"old_block starts with: {repr(old_block[:30])}")
print(f"old_block in data: {old_block in data}")

if old_block in data:
    data = data.replace(old_block, new_block)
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
    print('FAIL: old_block not found')
    # Debug: show exact lines
    lines = data.split('\n')
    for i in range(2128, 2136):
        if i < len(lines):
            print(f"Line {i+1}: {repr(lines[i][:80])}")