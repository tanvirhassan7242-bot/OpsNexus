#!/usr/bin/env python
# Replace emoji with text to fix syntax issues

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the emoji 📋 with regular text
content = content.replace('📋', 'Requisitions')

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Replaced emoji with text')