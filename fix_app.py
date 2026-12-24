#!/usr/bin/env python
import sys

# Read the file
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix 1: import traceback -> import traceback as _tb
if 'import traceback' in content and 'import traceback as _tb' not in content:
    content = content.replace('import traceback', 'import traceback as _tb', 1)
    print("Fix 1: Applied import traceback as _tb")
else:
    print("Fix 1: Already applied or not needed")

# Fix 2: indent conn.commit() inside init_db()
# Find the pattern: conn.commit() with no indent followed by conn.close() with 4-space indent
# We need to find the specific occurrence in init_db
old_fix2 = "conn.commit()\n    conn.close()"
# But we need to be more specific - find it within the init_db context
# The original was: conn.commit() at 0 indent, conn.close() at 4-space indent
# We want: both at 4-space indent

# Let's find the init_db function's conn.commit pattern
# The pattern after fix should be: both have 4-space indent
# Looking for: conn.commit() that's NOT indented, followed by conn.close() that IS indented

# Actually, let's just do a targeted replacement
# Find "conn.commit()" at the start of a line (with possible leading spaces)
import re
# Replace bare conn.commit() inside init_db - but we need to be careful
# The original file had conn.commit() with no indent, conn.close() with 4-space indent
# We want both with 4-space indent

# Let's look for the specific pattern
# The line "conn.commit()" should be replaced with "    conn.commit()"
# But only the one inside init_db

# Let me search for the pattern contextually
lines = content.split('\n')
found_fix2 = False
for i, line in enumerate(lines):
    if 'conn.commit()' in line and i > 0 and 'init_db' in lines[i-1] if i > 0 else False:
        # Found it, indent it
        lines[i] = '    ' + line.strip() if not line.startswith('    ') else line
        found_fix2 = True
        print(f"Fix 2: Line {i+1}: '{line.strip()}' -> '{lines[i]}'")
        break

if not found_fix2:
    # Try a simpler approach - replace the known pattern
    # From the git diff earlier: "conn.commit()" -> "    conn.commit()"
    # and "conn.close()" was already "    conn.close()"
    # Let's find conn.commit() that has no indentation
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped == 'conn.commit()' and i > 0 and 'Owner account' in lines[i-1]:
            lines[i] = '    conn.commit()'
            print(f"Fix 2: Line {i+1}: replaced bare conn.commit()")
            found_fix2 = True
            break

if found_fix2:
    content = '\n'.join(lines)
    with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print("Fix 2 file written")
else:
    print("Fix 2: Pattern not found, trying alternative...")

# Fix 3: Replace the requisitions panel HTML structure
# Find the old pattern and replace with new
old_pattern = """        # Bulk action button for requisitions
        req_bulk_btn = '<a href="/dashboard?tab=requisitions" style="background: #64748B; color: white; padding: 8px 16px; border-radius: 6px; text-decoration: none; font-size: 13px;">Reset</a>'
        # Bulk action button for requisitions
        <div class="panel">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">
                <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(requisitions)) + ''')</h3>
                <div>''' + req_bulk_btn + '''</div>
            </div>
            <form id="bulkDeleteReqForm" action="/bulk_delete_requisitions" method="POST">
                <table>
                    <thead>
                        <tr>
                            <th style="width: 30px; text-align: center;"><input type="checkbox" id="selectAllReq" onclick="toggleSelectAll(this, 'req-checkbox', 'bulkDeleteReqBtn')>' if perm("""
                            

                            
                        <input type="hidden" name="tab" value="requisitions"></th>
                            <th>ID</th>
                            <th>Employee</th>
                            <th>Request Type</th>
                            <th>Details</th>
                            <th>Status</th>
                            <th style="text-align: right;">Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        ''' + req_rows + '''
                    </tbody>
                </table>
            </form>
        </div>"""

new_pattern = """        # Bulk action button for requisitions
        req_bulk_btn = '<a href="/dashboard?tab=requisitions" style="background: #64748B; color: white; padding: 8px 16px; border-radius: 6px; text-decoration: none; font-size: 13px;">Reset</a>'
        # Bulk action button for requisitions
        content_area += '''<div class="panel">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">
                <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(requisitions)) + ''')</h3>
                <div>''' + req_bulk_btn + '''</div>
            </div>
            <form id="bulkDeleteReqForm" action="/bulk_delete_requisitions" method="POST">
                <table>
                    <thead>
                        <tr>
                            <th style="width: 30px; text-align: center;"><input type="checkbox" id="selectAllReq" onclick="toggleSelectAll(this, 'req-checkbox', 'bulkDeleteReqBtn')"></th>
                            <th>ID</th>
                            <th>Employee</th>
                            <th>Request Type</th>
                            <th>Details</th>
                            <th>Status</th>
                            <th style="text-align: right;">Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        ''' + req_rows + '''
                    </tbody>
                </table>
            </form>
        </div>'''"""

if old_pattern in content:
    print("Fix 3: Found old pattern, replacing...")
    content = content.replace(old_pattern, new_pattern)
    print("Fix 3: Pattern replaced successfully")
else:
    print("Fix 3: Old pattern NOT found exactly, searching for partial...")
    # Try partial replacements
    # First, wrap the panel div in content_area += '''
    if '<div class="panel">' in content and 'content_area +=' not in content.split('# Bulk action button for requisitions')[1] if '# Bulk action button for requisitions' in content else True:
        # The panel div exists as bare HTML, need to wrap it
        bulk_section = content.split('# Bulk action button for requisitions')[1] if '# Bulk action button for requisitions' in content else ''
        # Find the </div> that closes the panel
        # and wrap everything from <div class="panel"> to the closing </div> in content_area += '''
        print("  Panel div found, will attempt targeted fix")
    else:
        print("  Pattern already modified or different structure")

# Write the final file
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.write(content)
print('Final file written')