#!/usr/bin/env python
# Apply Fix 3: Wrap requisitions panel HTML in content_area += '''...'''

# Read the file as bytes
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'rb') as f:
    data = f.read()

lines = data.split(b'\n')

# Build the new lines 2497-2527 (0-indexed 2496-2526)
new_lines = [
    b'        # Bulk action button for requisitions',
    b'        req_bulk_btn = \'<a href="/dashboard?tab=requisitions" style="background: #64748B; color: white; padding: 8px 16px; border-radius: 6px; text-decoration: none; font-size: 13px;">Reset</a>\'',
    b'        # Bulk action button for requisitions',
    b'        content_area += '''<div class="panel">',
    b'            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">',
    b'                <h3 style="margin: 0;">\U0001f4cb Office Requisition List (\'\'\' + str(len(requisitions)) + \'\'\')</h3>',
    b'                <div>''' + req_bulk_btn + '''</div>',
    b'            </div>',
    b'            <form id="bulkDeleteReqForm" action="/bulk_delete_requisitions" method="POST">',
    b'                <table>',
    b'                    <thead>',
    b'                        <tr>',
    b"                            <th style=\"width: 30px; text-align: center;\"><input type=\"checkbox\" id=\"selectAllReq\" onclick=\"toggleSelectAll(this, 'req-checkbox', 'bulkDeleteReqBtn')\"></th>",
    b'                            <th>ID</th>',
    b'                            <th>Employee</th>',
    b'                            <th>Request Type</th>',
    b'                            <th>Details</th>',
    b'                            <th>Status</th>',
    b'                            <th style="text-align: right;">Action</th>',
    b'                        </tr>',
    b'                    </thead>',
    b'                    <tbody>',
    b"                        ''' + req_rows + '''",
    b'                    </tbody>',
    b'                </table>',
    b'            </form>',
    b'        </div>''',
]

print(f"Original lines 2497-2527 count: {len(lines[2496:2527])}")
print(f"New lines count: {len(new_lines)}")

# Replace
for i, new_line in enumerate(new_lines):
    lines[2496 + i] = new_line

# Join back
new_data = b'\n'.join(lines)

# Write back
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'wb') as f:
    f.write(new_data)

print("File rewritten successfully")

# Verify
import py_compile
try:
    py_compile.compile(r'E:\My Data Base My Work\OPS Nexus-project\app.py', doraise=True)
    print("Python compile: OK")
except py_compile.PyCompileError as e:
    print(f"Python compile ERROR: {e}")