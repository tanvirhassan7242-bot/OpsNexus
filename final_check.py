with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    content = f.read()

# Check _D3_HERO fix  
d3_ok = True
if "('', 'All Members List', '', 'Members', None)" in content:
    print('OK: employees tuple has None (Add Member removed)')
else:
    d3_ok = False
    print('FAIL: employees tuple not fixed')

if "('', 'User Profile', '', 'Accounts', None)" in content:
    print('OK: users tuple has None (Add User removed)')
else:
    d3_ok = False
    print('FAIL: users tuple not fixed')

# Check block structure
blocks_ok = True
if "elif tab == 'employees'" not in content:
    blocks_ok = False
    print('FAIL: employees elif block missing')
if "elif tab == 'requisitions'" not in content:
    blocks_ok = False
    print('FAIL: requisitions elif block missing')
if "No employees found." not in content:
    blocks_ok = False
    print('FAIL: empty state missing')

# Check toolbar
add_user_btn = content.count('add-user-btn')
toolbar_ok = True
if add_user_btn != 3:
    toolbar_ok = False
    print(f'FAIL: add-user-btn count = {add_user_btn}, expected 3')

if d3_ok and blocks_ok and toolbar_ok:
    print()
    print('=== ALL CHECKS PASSED ===')
else:
    print()
    print('=== SOME CHECKS FAILED ===')