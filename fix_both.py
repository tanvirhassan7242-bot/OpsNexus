#!/usr/bin/env python
# Apply Fix 2: indent conn.commit() and Fix 3: wrap requisitions panel in content_area +

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Fix 2: indent conn.commit() at line 357 (0-indexed 356)
if len(lines) > 356 and 'conn.commit()' in lines[356] and not lines[356].startswith('    '):
    lines[356] = '    conn.commit()\n'
    print('Fixed line 357: conn.commit() now indented')

# Fix 3: Replace lines 2500-2526 (1-indexed) = 0-indexed 2499-2525
# These 27 lines contain the bare <div class="panel"> HTML

new_lines = [
    '        content_area += ''' + '<div class="panel">\\n',
    '            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">\\n',
    '                <h3 style="margin: 0;">\\U0001f4cb Office Requisition List (' + ''' + str(len(requisitions)) + ''' + ''')</h3>\\n',
    '                <div>''' + req_bulk_btn + '''</div>\\n',
    '            </div>\\n',
    '            <form id="bulkDeleteReqForm" action="/bulk_delete_requisitions" method="POST">\\n',
    '                <table>\\n',
    '                    <thead>\\n',
    '                        <tr>\\n',
    "                            <th style=\"width: 30px; text-align: center;\"><input type=\"checkbox\" id=\"selectAllReq\" onclick=\"toggleSelectAll(this, 'req-checkbox', 'bulkDeleteReqBtn')\"></th>\\n",
    '                            <th>ID</th>\\n',
    '                            <th>Employee</th>\\n',
    '                            <th>Request Type</th>\\n',
    '                            <th>Details</th>\\n',
    '                            <th>Status</th>\\n',
    '                            <th style="text-align: right;">Action</th>\\n',
    '                        </tr>\\n',
    '                    </thead>\\n',
    '                    <tbody>\\n',
    "                        ''' + req_rows + '''\\n",
    '                    </tbody>\\n',
    '                </table>\\n',
    '            </form>\\n',
    '        </div>\\'\\'\\'\\n',
]

print('New lines count:', len(new_lines))

# Replace lines 2499-2525 (0-indexed), 27 lines
for i, new_line in enumerate(new_lines):
    if 2499 + i < len(lines):
        lines[2499 + i] = new_line

new_content = ''.join(lines)
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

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