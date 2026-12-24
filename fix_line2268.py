#!/usr/bin/env python
# Fix line 2268 _r_edit string termination

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find the _r_edit line (around line 2268, 1-indexed = 0-indexed 2267)
for i in range(2265, min(2275, len(lines))):
    line = lines[i]
    if '_r_edit' in line and 'onclick' in line:
        print('Found _r_edit at line', i+1)
        print('Current:', repr(line[:100]))
        # The line is missing the closing '))' for the Python string
        # Current ends with: r_details_js + 
        # Need to add: '))' to close the string and the tuple
        
        # Get the current line content and add the closing
        new_line = line.rstrip() + '))\n'
        lines[i] = new_line
        print('Fixed line', i+1, '- added closing ))')
        break

new_content = ''.join(lines)
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print('File written successfully')
"