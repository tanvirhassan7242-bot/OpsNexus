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