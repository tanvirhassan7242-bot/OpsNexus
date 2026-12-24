#!/usr/bin/env python
# Apply Fix 3: wrap requisitions panel HTML in content_area += '''...''' 
# and fix checkbox onclick and hidden input indentation

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Fix 3a: Change line 2500 (0-indexed 2499) from bare <div class="panel"> 
# to content_area += ''' wrapper
# Old line: '        <div class="panel">\n'
# New line: '        content_area +</div>\'\'\'>\n' - NO - need correct syntax

# The new line should be:         content_area +</div>\'\'\'>  4 spaces then content_area += '''<div class="panel">
lines[2499] = '        content_area +</div>\'\'\'>\n'
print('Set line 2499 to:', repr(lines[2499][:60]))

# Fix 3b: Fix the onclick checkbox - remove the if perm(...) fragment
# Look for the line with toggleSelectAll and if perm
for i in range(2499, len(lines)):
    line = lines[i]
    if "if perm" in line and "toggleSelectAll" in line:
        print('Found broken onclick at line', i+1)
        # The line has: onclick="toggleSelectAll(this, 'req-checkbox', 'bulkDeleteReqBtn')'> if perm(...)
        # We need to remove the ')> if perm part and keep just the onclick value
        # Find and replace the onclick attribute
        # Pattern: ...toggleSelectAll(this, 'req-checkbox', 'bulkDeleteReqBtn')'> if perm...
        # Replace with: ...toggleSelectAll(this, 'req-checkbox', 'bulkDeleteReqBtn")>
        import re
        # Replace the specific broken pattern
        new_line = line.replace(
            "'> if perm(\"\",\"\", ')",
            '">'
        )
        # Actually let me just remove the ' if perm part entirely
        # The broken part is: )'> if perm(\n\n\n                        <input type="hidden"...
        # Let me just strip the if perm fragment
        new_line = re.sub(r"' if perm\([^)]*\)", '', line)
        # But we also need to close the onclick string properly
        # The onclick currently ends with: ')'> if perm
        # We want: ")>
        new_line = line.replace("') if perm", '")')
        new_line = new_line.replace("'>", '">')
        lines[i] = new_line
        print('Fixed onclick at line', i+1)
        break

# Fix 3c: Fix the orphan <input type="hidden"> indentation
# Currently: '        <input type="hidden" name="tab" value="requisitions"></th>'
# Should be: '                            <input type="hidden" name="tab" value="requisitions"></th>'
for i in range(2499, len(lines)):
    if 'input type="hidden"' in lines[i] and 'name="tab"' in lines[i]:
        lines[i] = '                            <input type="hidden" name="tab" value="requisitions"></th>'
        print('Fixed hidden input at line', i+1)
        break

new_content = ''.join(lines)
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print('File written successfully')
print('Fix 3 applied!')