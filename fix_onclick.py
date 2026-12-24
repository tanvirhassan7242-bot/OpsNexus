#!/usr/bin/env python
# Fix the onclick checkbox issue

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the line with the broken onclick and if perm
# The pattern: onclick="toggleSelectAll(this, 'req-checkbox', 'bulkDeleteReqBtn')>' if perm(
lines = content.split('\n')
for i, line in enumerate(lines):
    if "if perm" in line and "toggleSelectAll" in line:
        print('Found broken onclick at line', i+1)
        print('Full line:', repr(line[:120]))
        # The line has: onclick="toggleSelectAll(this, 'req-checkbox', 'bulkDeleteReqBtn')'> if perm(
        # We need to change it to: onclick="toggleSelectAll(this, 'req-checkbox', 'bulkDeleteReqBtn')"
        # Replace: remove the ')> if perm part
        # Find the position after the onclick value and remove the if perm fragment
        
        # Strategy: replace the entire onclick attribute value
        # New onclick: onclick="toggleSelectAll(this, 'req-checkbox', 'bulkDeleteReqBtn')"
        import re
        # Match onclick="..."> if perm( and replace with onclick="...>"
        new_line = re.sub(
            r'onclick="toggleSelectAll\(this, .req-checkbox, .bulkDeleteReqBtn\)\' if perm',
            'onclick="toggleSelectAll(this, "req-checkbox", "bulkDeleteReqBtn")"',
            line
        )
        lines[i] = new_line
        print('Fixed onclick at line', i+1)
        break

content = '\n'.join(lines)

# Also fix the hidden input indentation if not already done
# Check for orphan <input type="hidden">
for i in range(len(lines)):
    if 'input type="hidden"' in lines[i] and 'name="tab"' in lines[i]:
        # Fix indentation - should be at th element level
        # Current might be: '        <input type="hidden" name="tab" value="requisitions"></th>'
        # Should be: '                            <input type="hidden" name="tab" value="requisitions"></th>'
        if lines[i].startswith('        '):
            lines[i] = '                            <input type="hidden" name="tab" value="requisitions"></th>'
            print('Fixed hidden input indentation at line', i+1)
        break

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('\nFile written successfully')