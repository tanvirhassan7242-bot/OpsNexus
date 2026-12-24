#!/usr/bin/env python
# Apply Fix 3: wrap requisitions panel HTML in content_area += '''...'''

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix 3: Replace bare <div class="panel"> with content_area += wrapper
# The old pattern - exact match from the file
old = '''        <div class="panel">'''
new = '''        content_area += '''<div class="panel">'''

if old in content:
    content = content.replace(old, new, 1)  # Only first occurrence
    print('Replaced opening div with content_area += wrapper')
else:
    print('old not found')

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Done')