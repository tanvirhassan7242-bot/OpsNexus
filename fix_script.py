#!/usr/bin/env python
# Apply Fix 2: indent conn.commit() and Fix 3: wrap requisitions panel in content_area +

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Fix 2: indent conn.commit() at line 357 (0-indexed 356)
if len(lines) > 356 and 'conn.commit()' in lines[356] and not lines[356].startswith('    '):
    lines[356] = '    conn.commit()\n'
    print('Fixed line 357: conn.commit() now indented')

# Fix 3: Replace lines 2500-2526 (1-indexed) = 0-indexed 2499-2525
# Read the exact content of those lines to build the old string

old_segment = ''.join(lines[2499:2526])
print('Old segment length:', len(old_segment))
print('Old segment starts with:', repr(old_segment[:50]))

# Build the new segment line by line as plain strings
new_0 = '        content_area += ''' + '<div class="panel">'
new_1 = '<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">'
new_2 = '<h3 style="margin: 0;">'
new_3 = '<div>' + req_bulk_btn + '</div>'
new_4 = '</div>'
new_5 = '<form id="bulkDeleteReqForm" action="/bulk_delete_requisitions" method="POST">'
new_6 = '<table>'
new_7 = '<thead>'
new_8 = '<tr>'
new_9 = ''

new_segment_lines = [
    new_0 + ',\\n',
    '            ' + new_1 + ',\\n',
    '                ' + new_2 + ' + ''' + str(len(requisitions)) + ''' + ''')</h3>,\\n',
    new_3 + ',\\n',
    new_4 + ',\\n',
    new_5 + ',\\n',
    new_6 + ',\\n',
    new_7 + ',\\n',
    new_8 + ',\\n',
    new_9,
]

print('New segment built')

# Replace lines 2499-2525 (0-indexed), 27 lines
for i in range(min(len(new_segment_lines), len(lines) - 2499)):
    lines[2499 + i] = new_segment_lines[i]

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