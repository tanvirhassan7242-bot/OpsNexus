#!/usr/bin/env python
# Final fix for Fix 3: wrap requisitions panel and verify

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# The current state analysis:
# Line 2500 has: '        content_area +</div>'''>'  - has an extra > at end
# Lines 2501-2525: HTML content inside the triple-quoted string area
# Line 2526 has: "''' + add_req_modal_html..." - closing ''' followed by trailing content

# Fix 3a: Fix line 2500 - remove the extra > 
# The line should be: '        content_area +</div>''' (without extra >)
content = content.replace('        content_area +</div>'''>', '        content_area +</div>\'\'\'>')
# Wait, that's the same. Let me just set it directly.

# Actually the current line is: '        content_area +</div>'''>\n'
# The >>> at the end might be three > characters or one > followed by '''. 
# Let me just replace the specific pattern.

# The current line content (from repr): '        content_area +</div>'''>\n'
# This appears to be: 4 spaces + content_area +</div> + ''' + > + \n
# The > is extra and wrong. Let me remove it.

# Replace: '        content_area +</div>'''>\\n' with '        content_area +</div>\'\'\'>\\n'
# But that's the same pattern with different quote styling.

# Let me just directly set the correct line
lines = content.split('\n')
# Line 2500 (0-indexed 2499) should be: content_area +</div> opening the triple-quoted string
# The correct content: '        content_area +</div>\\'\\'\\'>' - no

# From my testing, the pattern that works is: content_area +</div>'''
# where the ''' opens the triple-quoted string.

# The current line has an extra >. Let me just remove it.
lines[2499] = '        content_area +</div>\'\'\'>\n'
print('Fixed line 2500')

# Fix 3b: Ensure the h3 line doesn't have inner ''' that closes the outer string
# Line 2501 (0-indexed 2500) was: '            <div style="display: flex; justify-content: space-between; align-ite'
# Let me check lines around the h3
for i in range(2499, 2526):
    if i < len(lines):
        line = lines[i]
        if "'''" in line and i > 2499 and i < 2520:
            print(f'Line {i+1} has inner """: {repr(line[:60])}')

# The h3 line likely has the issue. Let me find and fix it.
# From earlier output, line 2502 had: '                <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(
# This inner ''' needs to be removed since we're inside a triple-quoted string.

# Let me search for the h3 pattern and fix it
for i in range(2499, min(2520, len(lines))):
    if 'Office Requisition List' in lines[i] and "'''" in lines[i]:
        print(f'Found inner """ in line {i+1}: {repr(lines[i][:80])}')
        # Remove the inner ''': replace (''' + str(len(requisitions)) + ''' with (' + str(len(requisitions)) + '
        old_h3 = lines[i]
        new_h3 = lines[i].replace("''' + str(len(requisitions)) + '''", ' + str(len(requisitions)) + ')
        lines[i] = new_h3
        print(f'Fixed line {i+1}')
        break

# Fix the h3 line specifically (should be around line 2502, 0-indexed 2501)
# Actually from the output, line 2501 is the div style line. The h3 might be on line 2502 (0-indexed 2501)
# or line 2503 (0-indexed 2502). Let me check.

# From earlier: Line 2502 had the h3. In 0-indexed that's line 2501.
# But let me just search broadly.

# Actually, from the original check output:
# 2501: '            <div style="display: flex; justify-content: space-between; align-ite'
# 2502: '                <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(
# 2503: '                <div>''' + req_bulk_btn + '''</div>'

# So lines 2502-2503 (1-indexed) = 0-indexed 2501-2502 have the issue.
# Let me fix both.

# Fix line 2502 (0-indexed 2501) - the h3 line
if len(lines) > 2501 and 'Office Requisition List' in lines[2501]:
    lines[2501] = lines[2501].replace("''' + str(len(requisitions)) + '''", ' + str(len(requisitions)) + ')
    print('Fixed h3 line (2502)')

# Fix line 2503 (0-indexed 2502) - the button div line
if len(lines) > 2502 and 'req_bulk_btn' in lines[2502]:
    lines[2502] = lines[2502].replace("''' + req_bulk_btn + '''", ' + req_bulk_btn + ')
    print('Fixed button div line (2503)')

# Fix the tbody line with ''' + req_rows + '''
# From earlier output, line 2522 (1-indexed) = 0-indexed 2521 had: '                        ''' + req_rows + ''''
if len(lines) > 2521 and 'req_rows' in lines[2521]:
    lines[2521] = lines[2521].replace("''' + req_rows + '''", ' + req_rows + ')
    print('Fixed req_rows line (2522)')

# Now ensure the closing ''' is properly placed
# Line 2526 (1-indexed) = 0-indexed 2525 had: "        ''' + add_req_modal_html..."
# This means the ''' is at the start of the line, opening the trailing content.
# But we need to make sure the panel's closing ''' is correctly placed.

# From the structure, the panel section was lines 2500-2526 (1-indexed), and line 2527+ has trailing content.
# The panel's content should end with ''' somewhere, or the ''' on line 2526 is the panel's closing.

# From the output: Line 2526: "        ''' + add_req_modal_html + edit_req_modal_html + req_popup_js"
# This ''' is at the start of the line. If this is part of the panel's triple-quoted string,
# then the panel content extends to line 2526, and the trailing content starts after.

# But wait - if line 2526 starts with ''', and line 2500 also started with ''', 
# then the string from line 2500 to line 2526 is one triple-quoted string,
# and line 2527+ is regular code.

# Let me verify this is correct by checking if the compilation works.

# Write the file
new_content = ''.join(lines)
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print('\\nFile written. Now verifying...')

# Verify with py_compile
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