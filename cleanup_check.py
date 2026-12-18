#!/usr/bin/env python3
import sys

with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', 'r') as f:
    lines = f.readlines()

# 1. Remove employees second box (add_form_section with modal HTML) - already done, verify
# Check if it's already removed
content = ''.join(lines)
if 'add_form_section' in content:
    print("WARNING: add_form_section still present")
else:
    print("OK: employees second box already removed")

# 2. Remove requisitions popup section
# Look for the filter popup HTML block
if '# Popup for' in content:
    print("WARNING: requisitions popup section still present")
else:
    print("OK: requisitions popup section already removed")

# 3. Check users-toolbar
if 'users-toolbar' in content:
    print("WARNING: users-toolbar still present")
else:
    print("OK: users-toolbar already removed")

# 4. Check for second boxes in settings/reports
# Reports second box should already have empty actions_html
# Settings should also have empty

# 5. Fix modal OK bug - inspect POST redirects
# Look for /add_employee, /add_requisition, /create_user, /update_requisition* handlers
# that preserve show_add / show_add_req query params

print("\n--- Checking modal/alert logic ---")

# 6. Delete junk scripts
import os
for f in ['remove_boxes.py', 'fix_app.py', 'fix2.py', 'rem_emp_box.py', 'rem_req_pop.py', 'del_users_toolbar.py', 'del2.py']:
    fp = os.path.join(r'E:\\My Data Base My Work\\OPS Nexus-project\\OpsNexus', f)
    if os.path.exists(fp):
        os.remove(fp)
        print(f"Deleted junk script: {f}")
    else:
        print(f"not found: {f}")

print("\nDone with cleanup check")
