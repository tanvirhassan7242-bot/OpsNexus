with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    data = f.read()

# Replace the empty emp_rows with a proper loop over employees
old = "    elif tab == 'employees':\n            emp_rows = '''''"

new = "    elif tab == 'employees':\n        emp_rows = '''\n        if len(employees) == 0:\n            emp_rows = '<tr><td colspan=\"5\" style=\"text-align: center; color: #64748b;\">No employees found.</td></tr>'\n        else:\n            serial = 1\n            for emp in employees:\n                emp_rows += f'''\n                <tr>\n                    <td style=\"width: 30%;\">{esc(emp['name']) if isinstance(emp, dict) else esc(str(emp))}</td>\n                    <td style=\"width: 25%;\">{esc(emp['designation']) if isinstance(emp, dict) else ''}</td>\n                    <td style=\"width: 20%;\">{esc(emp['phone']) if isinstance(emp, dict) else ''}</td>\n                    <td style=\"width: 15%;\">{esc(emp['operator']) if isinstance(emp, dict) else ''}</td>\n                    <td style=\"width: 10%;\">{esc(emp['status']) if isinstance(emp, dict) else ''}</td>\n                </tr>'''\n        '''

if old in data:
    data = data.replace(old, new)
    with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w') as f:
        f.write(data)
    print("Fixed employees block: added loop over employees list")
else:
    print("old string not found - checking exact match...")
    # Debug
    lines = data.split('\n')
    for i in range(2130, 2135):
        if i < len(lines):
            print(f"Line {i+1}: {repr(lines[i][:60])}")