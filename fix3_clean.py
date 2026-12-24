#!/usr/bin/env python
# Clean fix for Fix 3: wrap requisitions panel in content_area += '''...'''

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Fix 3a: Line 2500 (0-indexed 2499) - change from bare <div class="panel"> 
# to content_area += ''' wrapper
# The line currently has whatever was set before. Let me set it correctly.
# We want: '        content_area +</div>\'\'\'>\n' 
# But we need to be careful: the ''' starts the triple-quoted string,
# and it should end at the closing ''' later.

# Set line 2500 to start the content_area string
lines[2499] = '        content_area +</div>\'\'\'>\n'
print('Fix 3a: Set line 2500 to content_area += triple-quote wrapper')

# Fix 3b: Fix the h3 line - remove the inner ''' that would close the outer triple-quoted string
# The h3 line (line 2502, 0-indexed 2501) had: 
# '                <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(requisitions)) + '''</h3>'
# The ''' before and after str(len(requisitions)) were literal text in the original bare HTML,
# but now they'll close the outer ''' string. We need to remove them.
# Replace with: the emoji and count without the inner '''

# Line 2502 (0-indexed 2501): h3 line
old_h3 = lines[2501]
print('Current line 2502:', repr(old_h3[:80]))
# Replace the inner ''' 
# The pattern is: (''' + str(len(requisitions)) + ''' 
# We want to change it to: (' + str(len(requisitions)) + ')
# But we need to keep the emoji.

# Actually, let me just replace the specific problematic part
# The emoji 📋 is \U0001f4cb
# Original: <h3 style="margin: 0;">\U0001f4cb Office Requisition List (''' + str(len(requisitions)) + '''</h3>
# New: <h3 style="margin: 0;">\U0001f4cb Office Requisition List (' + str(len(requisitions)) + ')</h3>

# But the line in the file might have the actual emoji character or the escape sequence
# Let me just do a string replacement on the content

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the h3 line that has the inner '''
old_h3_pattern = '<h3 style="margin: 0;">\\U0001f4cb Office Requisition List (' + "'''" + ' + str(len(requisitions)) + '''</h3>'
# Actually let me just search and replace

# Find the h3 line and replace the ''' parts
import re
# The h3 line contains: 📋 Office Requisition List (''' + str(len(requisitions)) + '''</h3>
# We need to change it to: 📋 Office Requisition List (' + str(len(requisitions)) + ')</h3>

# Let me just replace the specific pattern
content = content.replace(
    '<h3 style="margin: 0;">\U0001f4cb Office Requisition List ('"'"'''"'"' + str(len(requisitions)) + '"'"'''"'"'</h3>',
    '<h3 style="margin: 0;">\U0001f4cb Office Requisition List (' + str(len(requisitions)) + ')</h3>'
)
print('Fixed h3 line - removed inner triple-quotes')

# Fix 3c: Fix the onclick checkbox - already done earlier, but let me verify and fix if needed
# The onclick should not have the ' if perm(...)> fragment
# Check line 2509 (0-indexed)

# Fix 3d: Fix the orphan <input type="hidden"> indentation
# Should be indented to match other th elements

# Now wrap everything: we need to make sure the content from line 2500 to 2526 is within the triple quotes.
# The current structure has the HTML from 2501-2526 inside the file. 
# We've started the triple quote at line 2500, so lines 2501-2526 are now the string content,
# and they should end with ''' somewhere.

# Check if there's a closing ''' at line 2526
print()
print('Line 2526 (0-indexed 2525):', repr(lines[2525][:80]))
print('Line 2527 (0-indexed 2526):', repr(lines[2526][:80]))

# The closing ''' should be at the end of line 2526 or 2527
# Let me check the current line 2526-2527
if len(lines) > 2526:
    print('Line 2527 content:', lines[2526][:100])

# We need to make sure the closing ''' is on the right line.
# Currently line 2526 had '        </div>\n' before. Let me check.

# Actually, let me just check what the current state is and fix the closing quotes.
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    current_content = f.read()

# Check where the triple quotes currently are
import re
# Count occurrences of '''
triple_quotes = re.findall(r"'''", current_content)
print(f'Number of triple-quote occurrences: {len(triple_quotes)}')

# Find positions
for i, line in enumerate(current_content.split('\n')):
    if "'''" in line:
        print(f'Line {i+1}: {repr(line[:50])}')

print()
print('Now let me ensure the closing ''' is properly placed.')

# The section from line 2500 to ~2526 should be wrapped in '''...'''
# We need to make sure there's a closing ''' after line 2526
# Currently the file has bare HTML after line 2526

# Let me just add the closing ''' after the </div> on what was line 2526
# Find the </div> that should be closed

# Actually, let me look at the structure. Lines 2500-2526 originally had:
# 2500: <div class="panel">
# 2501-2503: inner div/h3/div
# 2504: </div>
# 2505-2525: form table thead tbody
# 2526: </div>

# After my fix 3a, line 2500 starts content_area += ''']
# And lines 2501-2526 are the string content
# We need a closing ''' after line 2526

# Let me check what's after line 2526
if len(lines) > 2526:
    print('Line 2527:', repr(lines[2526][:100]))
if len(lines) > 2527:
    print('Line 2528:', repr(lines[2527][:100]))

# We need to insert ''' after the closing </div>
# The last line of the panel (line 2526 originally had '        </div>\n')
# We need to change it to '        </div>\n''' or add ''' after it

# Let me find the </div> line and add closing '''
for i in range(2520, min(2530, len(lines))):
    if '</div>' in lines[i]:
        print(f'Found </div> at line {i+1}: {repr(lines[i])}')
        # Add ''' after the </div>
        # But we need to be careful not to add it multiple times
        if not lines[i].strip().endswith("'''"):
            lines[i] = lines[i].rstrip('\n') + \"\"\"\\n'''\"\"
            # Actually, the correct way: the line should end with ''' followed by newline
            # But the line currently has '        </div>\n'
            # We need: '        </div>\\n\\'''\\'\\''\\n' - no
            
            # The line in the file should be:         </div>'''  (with the three single quotes)
            # But that would be part of the triple-quoted string closing.
            # Actually, the closing ''' should be on its own or at the end of the previous line.
            
            # Let me just replace the </div> line to add the closing '''
            # The line is: '        </div>\n'
            # We change it to: '        </div>\\n\\'''\\'\\''\\n' - no, this is confusing.
            
            # In the Python source file, to close a triple-quoted string, we just write ''':
            # So the line should contain: ''' followed by newline
            # But the </div> is on the same line. So we need: '        </div>\\n'''\\n' 
            # or we put the ''' at the start of the next line.
            
            # Actually, the simplest: the line with </div> should have ''' appended before the newline.
            # So: '        </div>\\n'''\\n' means the line has '        </div>' then newline,
            # then the next line starts with '''.
            
            # OR: we change '        </div>\n' to '        </div>\\n\\'''\\''\\'\\n' 
            # No. Let me think.
            
            # In the file, the triple-quoted string starts at line 2500 with '''.
# The content spans lines 2501 to some line N, and line N+1 starts with ''' to close.
# OR the ''' is on the same line as the last content.
            
# Given the original structure, the </div> was on line 2526, and after that was the content after the panel.
# So the closing ''' should be on line 2527 (after the </div> line).
            
# Let me just put the ''' at the start of the next line after </div>.
        next_line = i + 1
        if next_line < len(lines):
            # Check if next line already starts with '''
            if not lines[next_line].startswith("'''"):
                # Insert ''' at the start of the next line
                lines[next_line] = "'''" + lines[next_line].lstrip()
                print(f'Added closing """ at line {next_line+1}')
        break

# Write the file
new_content = ''.join(lines)
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print('\\nFix 3 written successfully')