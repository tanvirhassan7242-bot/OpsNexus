with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# We want to replace lines 2132-2132 (the emp_rows = ''''' line)
# with the new emp_rows block that loops over employees.

# Line 2131 (0-indexed) is: '    elif tab == 'employees':'
# Line 2132 (0-indexed) is: '            emp_rows = \'\'\'\'\''
# Line 2133 (0-indexed) is: '                <div style="display: flex...'

# Strategy:
# 1. Keep lines 0 to 2131 (the elif line)
# 2. Replace/insert the new emp_rows block after the elif line
# 3. Keep lines 2132 onwards (which starts with the old emp_rows line, but we'll skip it)

# Actually, lines[:2132] = indices 0 to 2131
# lines[2132:] = indices 2132 onwards

# We want:
# - Keep lines 0 to 2131 (including the elif line)
# - Add new emp_rows block
# - Then add what was originally from line 2132 onwards

new_emp_block = [
    "        if len(employees) == 0:",
    '            emp_rows = "<tr><td colspan=\"5\" style="text-align: center; color: #64748b;">No employees found.</td></tr>"',
    "        else:",
    "            serial = 1",
    "            for emp in employees:",
    '                emp_rows += "<tr><td style="width: 30%;">" + esc(emp["name"] if isinstance(emp, dict) else str(emp)) + "</td><td style="width: 25%;"></td><td style="width: 20%;"></td><td style="width: 15%;"></td><td style="width: 10%;"></td></tr>"',
    "",
]

output_lines = lines[:2132]  # indices 0 to 2131 (the elif line)
output_lines.extend(new_emp_block)
output_lines.extend(lines[2132:])  # the rest starting from old emp_rows line

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.writelines(output_lines)

print("SUCCESS: Fixed employees block - added loop over employees list")

# Verify
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    c = f.read()
if 'for emp in employees:' in c:
    print('CONFIRMED: employees loop present')
if 'No employees found.' in c:
    print('CONFIRMED: empty state present')