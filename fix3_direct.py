#!/usr/bin/env python
# Direct fix for Fix 3

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Fix line 2500 (0-indexed 2499): set to content_area + triple-quote wrapper
lines[2499] = '        content_area +</div>\'\'\'>\n'
print('Fixed line 2500:', repr(lines[2499][:50]))

# Fix the h3 line (line 2502, 1-indexed = 0-indexed 2501)
# Original had: '                <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(
# Need to remove the inner ''' since we're inside a triple-quoted string
if len(lines) > 2501:
    old_h3 = lines[2501]
    # Replace (''' + str(len(requisitions)) + ''' with (' + str(len(requisitions)) + '
    new_h3 = old_h3.replace("''' + str(len(requisitions)) + '''", ' + str(len(requisitions)) + ')
    lines[2501] = new_h3
    print('Fixed h3 line 2502:', repr(lines[2501][:60]))

# Fix the button div line (line 2503, 1-indexed = 0-indexed 2502)
# Original had: '                <div>''' + req_bulk_btn + '''</div>'
if len(lines) > 2502:
    old_div = lines[2502]
    new_div = old_div.replace("''' + req_bulk_btn + '''", ' + req_bulk_btn + ')
    lines[2502] = new_div
    print('Fixed button div line 2503:', repr(lines[2502][:60]))

# Fix the req_rows line (line 2522, 1-indexed = 0-indexed 2521)
# Original had: '                        ''' + req_rows + ''''
if len(lines) > 2521:
    old_rows = lines[2521]
    new_rows = old_rows.replace("''' + req_rows + '''", ' + req_rows + ')
    lines[2521] = new_rows
    print('Fixed req_rows line 2522:', repr(lines[2521][:60]))

# Write the file
new_content = ''.join(lines)
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print('\nFile written successfully')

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