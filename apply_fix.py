#!/usr/bin/env python
# Apply Fix 2: indent conn.commit() and Fix 3: wrap requisitions panel in content_area +

import sys

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix 2: indent conn.commit() - find the unindented one after the admin UPDATE
lines_list = content.split('\n')
for i, line in enumerate(lines_list):
    if 'conn.commit()' in line and not line.strip().startswith('    ') and not line.strip().startswith('#'):
        lines_list[i] = '    conn.commit()'
        print('Fixed conn.commit at line ' + str(i+1))
        break

content = '\n'.join(lines_list)

# Fix 3: Replace bare <div class="panel"> with content_area += wrapper
# Build old and new strings carefully

old = '        <div class="panel">\\n            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">\\n                <h3 style="margin: 0;">\\U0001f4cb Office Requisition List (' + ''' + str(len(requisitions)) + ''' + ''')</h3>\\n                <div>''' + req_bulk_btn + '''</div>\\n            </div>\\n            <form id="bulkDeleteReqForm" action="/bulk_delete_requisitions" method="POST">\\n                <table>\\n                    <thead>\\n                        <tr>\\n                            <th style="width: 30px; text-align: center;"><input type="checkbox" id="selectAllReq" onclick="toggleSelectAll(this, 'req-checkbox', 'bulkDeleteReqBtn')>' if perm("""\\n\n                            \\n\n                        <input type="hidden" name="tab" value="requisitions"></th>\\n                            <th>ID</th>\\n                            <th>Employee</th>\\n                            <th>Request Type</th>\\n                            <th>Details</th>\\n                            <th>Status</th>\\n                            <th style="text-align: right;">Action</th>\\n                        </tr>\\n                    </thead>\\n                    <tbody>\\n                        ''' + req_rows + '''\\n                    </tbody>\\n                </table>\\n            </form>\\n        </div>'

new = '        content_area += '''<div class="panel">\\n            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">\\n                <h3 style="margin: 0;">\\U0001f4cb Office Requisition List (' + ''' + str(len(requisitions)) + ''' + ''')</h3>\\n                <div>''' + req_bulk_btn + '''</div>\\n            </div>\\n            <form id="bulkDeleteReqForm" action="/bulk_delete_requisitions" method="POST">\\n                <table>\\n                    <thead>\\n                        <tr>\\n                            <th style="width: 30px; text-align: center;"><input type="checkbox" id="selectAllReq" onclick="toggleSelectAll(this, 'req-checkbox', 'bulkDeleteReqBtn')"></th>\\n                            <th>ID</th>\\n                            <th>Employee</th>\\n                            <th>Request Type</th>\\n                            <th>Details</th>\\n                            <th>Status</th>\\n                            <th style="text-align: right;">Action</th>\\n                        </tr>\\n                    </thead>\\n                    <tbody>\\n                        ''' + req_rows + '''\\n                    </tbody>\\n                </table>\\n            </form>\\n        </div>\\'\\'\\'\\n'''

print('Old in content: ' + str(old in content))

if old in content:
    content = content.replace(old, new)
    print('Fixed panel wrapping')
else:
    print('Old pattern not found exactly')
    # Debug: show what's around line 2500
    lines = content.split('\\n')
    for i in range(2498, 2510):
        if i < len(lines):
            if 'panel' in lines[i].lower():
                print('  Line ' + str(i+1) + ': ' + repr(lines[i][:60]))

# Write back
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('File written successfully')

# Verify
import py_compile
try:
    py_compile.compile(r'E:\My Data Base My Work\OPS Nexus-project\app.py', doraise=True)
    print('Python compile: OK - zero errors')
except py_compile.PyCompileError as e:
    print('Python compile ERROR: ' + str(e))

# Test import
try:
    exec(compile(open(r'E:\My Data Base My Work\OPS Nexus-project\app.py').read(), 'app.py', 'exec'))
    print('Import OK')
except Exception as e:
    print('Import error: ' + str(e))