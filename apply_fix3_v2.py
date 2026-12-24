#!/usr/bin/env python
# Apply Fix 3: wrap requisitions panel HTML in content_area += '''...'''

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Fix 3a: Change line 2500 (0-indexed 2499) from bare <div class="panel">
# to content_area += ''' wrapper
# The old line: '        <div class="panel">\n'
# New line: '        content_area +</div>\'\'\'>\n' - opens triple-quoted string

# But from testing, the pattern that works is: content_area +</div>'''
# where the ''' opens the triple-quoted string.

# Let me set line 2500 to start the triple-quoted string
lines[2499] = '        content_area +</div>\'\'\'>\n'
print('Fix 3a: Set line 2500 to content_area + triple-quote wrapper')

# Fix 3b: Fix the h3 line - remove inner ''' that closes the outer triple-quoted string
# Line 2502 (1-indexed) = 0-indexed 2501 had: '                <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(
# Replace the inner '''
if len(lines) > 2501:
    old_h3 = lines[2501]
    new_h3 = old_h3.replace("''' + str(len(requisitions)) + '''", ' + str(len(requisitions)) + ')
    lines[2501] = new_h3
    print('Fix 3b: Fixed h3 line')

# Fix 3c: Fix the button div line (line 2503, 1-indexed = 0-indexed 2502)
# Original: '                <div>''' + req_bulk_btn + '''</div>'
if len(lines) > 2502:
    old_div = lines[2502]
    new_div = old_div.replace("''' + req_bulk_btn + '''", ' + req_bulk_btn + ')
    lines[2502] = new_div
    print('Fix 3c: Fixed button div line')

# Fix 3d: Fix the req_rows line (line 2522, 1-indexed = 0-indexed 2521)
# Original: '                        ''' + req_rows + ''''
if len(lines) > 2521:
    old_rows = lines[2521]
    new_rows = old_rows.replace("''' + req_rows + '''", ' + req_rows + ')
    lines[2521] = new_rows
    print('Fix 3d: Fixed req_rows line')

# Fix 3e: Fix the onclick checkbox - remove the if perm(...) fragment
# From earlier, line 2509 had the broken onclick with if perm
# The fix was already done earlier (removed ' if perm part)
# Let me verify and fix if needed
for i in range(2499, min(2515, len(lines))):
    if 'if perm' in lines[i] and 'toggleSelectAll' in lines[i]:
        # Remove the if perm fragment
        lines[i] = lines[i].replace("'> if perm", '">')
        print('Fix 3e: Fixed onclick at line', i+1)
        break

# Fix 3f: Fix the orphan <input type="hidden"> indentation
# Should be: '                            <input type="hidden" name="tab" value="requisitions"></th>'
for i in range(2499, len(lines)):
    if 'input type="hidden"' in lines[i] and 'name="tab"' in lines[i]:
        if not lines[i].startswith('                            '):
            lines[i] = '                            <input type="hidden" name="tab" value="requisitions"></th>'
            print('Fix 3f: Fixed hidden input indentation at line', i+1)
        break

# Write the file
new_content = ''.join(lines)
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print('\nFix 3 applied')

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