#!/usr/bin/env python
"""Fix line 2756 brace issue"""
with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', 'r') as f:
    lines = f.readlines()

# Line 2756 (0-indexed: 2755)
# Current: "            document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();));"
# 
# Fix: change the single } before ) to }}
# New line should be: "            document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}});"

old_line = "            document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();));"
new_line = "            document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}});"

print(f"Old: {repr(old_line)}")
print(f"New: {repr(new_line)}")

# Replace
lines[2755] = new_line + "\n"

with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', 'w') as f:
    f.writelines(lines)

print("Fixed line 2756")