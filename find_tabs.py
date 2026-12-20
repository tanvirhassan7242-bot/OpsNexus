import re
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py.bak', 'r') as f:
    content = f.read()
matches = re.finditer(r"elif tab == '(\w+)':", content)
for m in matches:
    print(m.group(1))