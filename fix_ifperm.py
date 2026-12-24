#!/usr/bin/env python
# Fix the if perm pattern in onclick

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# The broken pattern in onclick: ...')'> if perm(
# We need to change it to just close the onclick string properly
# Replace: ')> if perm(' with "))

content = content.replace(
    "') if perm",
    '")'
)

# Also handle the case where it's "'> if perm("
content = content.replace(
    "'> if perm(",
    '")'
)

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Fixed if perm pattern')

# Verify the onclick line
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()
for i in range(2505, 2515):
    if i < len(lines):
        print(f'{i+1}: {lines[i][:100]}')