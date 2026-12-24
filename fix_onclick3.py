#!/usr/bin/env python
# Fix the onclick if perm pattern

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the if perm fragment - the pattern is: ') if perm'
# Replace with just: ')'
import re
content = re.sub(r"'\) if perm", "\))", content)

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Fixed onclick if perm pattern')