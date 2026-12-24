#!/usr/bin/env python
# Fix the _r_edit string termination issue

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find and fix the _r_edit line
# The current line has: _r_edit = ('<a href="#" onclick="openEditReqModal(' + str(req['id']) + ', ' + r_type_js + ', ' + r_details_js + 
# It needs: _r_edit = ('<a href="#" onclick="openEditReqModal(' + str(req['id']) + ', ' + r_type_js + ', ' + r_details_js + '))')

# Replace the malformed line
old_r_edit = '_r_edit = ('"<a href=\"#\" onclick=\"openEditReqModal(' + str(req['id']) + ', ' + r_type_js + ', ' + r_details_js + '
'
new_r_edit = '_r_edit = ('"<a href=\"#\" onclick=\"openEditReqModal(' + str(req['id']) + ', ' + r_type_js + ', ' + r_details_js + '))'

content = content.replace(old_r_edit, new_r_edit)

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Fixed _r_edit line')