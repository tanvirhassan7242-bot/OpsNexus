with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    content = f.read()

# Find and replace the _D3_HERO tuples
# The 5-element tuples with toolbar labels need to have the 5th element set to None

old_employees = "('', 'All Members List', '', 'Members', 'Add Member')"
old_users = "('', 'User Profile', '', 'Accounts', 'Add User')"

new_content = content.replace(old_employees, "('', 'All Members List', '', 'Members', None)")
new_content = new_content.replace(old_users, "('', 'User Profile', '', 'Accounts', None)")

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w') as f:
    f.write(new_content)

print('_D3_HERO fix applied successfully')