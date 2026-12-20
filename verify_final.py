with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    content = f.read()

# Check _D3_HERO fix
if "('', 'All Members List', '', 'Members', None)" in content:
    print('OK: employees tuple has None (Add Member removed)')
else:
    print('FAIL: employees tuple not fixed')

if "('', 'User Profile', '', 'Accounts', None)" in content:
    print('OK: users tuple has None (Add User removed)')
else:
    print('FAIL: users tuple not fixed')

# Check employees block
if "elif tab == 'employees'" in content:
    print('OK: employees elif block present')
else:
    print('FAIL: employees elif block missing')

# Check requisitions
if "elif tab == 'requisitions'" in content:
    print('OK: requisitions elif block present')
else:
    print('FAIL: requisitions elif block missing')

# Check add-user-btn count  
add_user_btn = content.count('add-user-btn')
print(f'add-user-btn occurrences: {add_user_btn} (expected 3: 2 CSS + 1 toolbar button)')

# Verify employees block content
if "<h2 style=\"margin: 0; color: var(--text); font-size: 20px;\">All Members List</h2>" in content:
    print('OK: All Members List header found in employees block')

if "No employees found." in content:
    print('OK: Empty state "No employees found." present')