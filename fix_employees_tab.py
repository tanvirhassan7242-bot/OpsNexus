#!/usr/bin/env python
import re

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    content = f.read()

# The exact old pattern - need to match the triple-quoted raw string start
old = "        if not bv_labels:\n            bv_labels, bv_budget, bv_expense = ['--'], [0], [0]\n        content_area = '''\n"

new = "        if not bv_labels:\n            bv_labels, bv_budget, bv_expense = ['--'], [0], [0]\n        elif tab == 'employees':\n            emp_rows = ''\n            for emp in employees:\n                status = emp['status']\n                status_style = 'background:#dcfce7;color:#15803d' if status == 'Active' else ('background:#fef3c7;color:#92400e' if status == 'Pending' else 'background:#fee2e2;color:#b91c1c')\n                emp_rows += f'''<tr>\n              <td><b>{esc(emp['name'])}</b></td><td>{esc(emp['designation'] or '-')}</td>\n              <td>{esc(emp['phone'] or '-')}</td><td>{esc(status)}</td>\n              <td>{esc(emp['operator'] or '-')}</td><td>{esc(emp['created_date'] or '-')}</td>\n              <td><button class='btn-delete' onclick='return confirm(\\x27Delete this employee?\\x27)'>Delete</button></td>\n            </tr>'''\n            content_area = '''\n"

if old in content:
    content = content.replace(old, new)
    print('✓ Replacement successful - employees tab content added')
else:
    print('✗ Pattern not found')
    # Debug: find the exact location
    idx = content.find("if not bv_labels:")
    if idx >= 0:
        print('Found at index', idx)
        print(repr(content[idx:idx+200]))

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w') as f:
    f.write(content)

print('✓ File written')