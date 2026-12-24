#!/usr/bin/env python
# Fix line 2500 (0-indexed 2499) to properly start content_area += ''' wrapper

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# The current line 2500 is: '        content_area +</div>''>\n' (wrong)
# We need to fix it to properly start the triple-quoted string
# The correct line should be: '        content_area +</div>\'\'\'>\n'
# But that has the problem that the inner ''' in the h3 line will close it.

# Let me look at what the current state is
print('Current line 2500:', repr(lines[2499]))
print('Current line 2501:', repr(lines[2500][:80]))
print('Current line 2502:', repr(lines[2501][:80]))
print('Current line 2503:', repr(lines[2502][:80]))

# The problem: the original code had ''' at line 2502 inside the h3 text
# '                <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(
# This inner ''' was fine when the HTML was bare, but now that we've started a triple-quoted
# string at line 2500, this inner ''' will close it prematurely.

# Solution: we need to either:
# 1. Remove the inner ''' from line 2502 and use a different way to include the emoji/html
# 2. Or structure the triple quotes differently

# Let me check what's on lines 2501-2503 now
print()
print('--- Checking for inner triple-quotes ---')
line2502 = lines[2501]
# Look for '''
if "'''" in line2502:
    print('Found inner """ in line 2502')
    # We need to handle this - the inner ''' needs to be escaped or the string structure changed
    
# Actually, looking at the original code structure more carefully:
# The original had bare HTML like:
# <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(requisitions)) + '''</h3>
# This uses ''' inside the HTML text, not as Python string delimiters - wait, but this is a Python file
# So how did this work originally? The ''' must have been inside a string already, or...
# Actually, looking at the original state before any fixes, the requisitions panel was NOT inside a string.
# It was bare HTML printed somewhere. The ''' inside the h3 text was just literal text, not Python syntax.
# But now that we're wrapping it in content_area += '''...''', the inner ''' becomes a problem.

# The fix: we need to replace the inner ''' with something else, or change the string delimiters.
# Option: use different triple-quote style, but Python only has ''' or """.

# Best approach: replace the inner ''' with a different representation
# The emoji 📋 can be represented differently, or we can use string concatenation to avoid the '''.

# Let me just replace the inner ''' with something that doesn't break the outer string.
# The line is: <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(
# We can change ''' to something like chr(39)+chr(39)+chr(39) but that's still '''.
# Or we can use: "'''" inside a different context, or just use regular quotes.

# Actually, the simplest fix: replace the inner ''' with a different string that produces the same visual effect
# or just remove the emoji and use regular text.

# Let me check what the actual requirement is. The task says "wrap requisitions panel HTML in content_area += '''...'''"
# So we need the triple quotes to work. The inner ''' in the h3 text needs to be escaped or avoided.

# Option: use """ instead of ''' for the outer wrapper, but Python doesn't allow mixing """
# within '''...''' easily.

# Option: replace the inner ''' with something like ' + "''" + ' or just use regular double quotes for the h3

# Let me just rewrite lines 2500-2503 completely to make the triple quotes work.

# The new structure should be:
# Line 2500: content_area += '''<div class="panel">...
# Lines 2501-2503: HTML content (with the inner ''' replaced)
# Line 2526 (or wherever): closing '''

# Let me just replace the problem line
# Change the inner ''' to use regular quotes or string concatenation

# Replacement for line 2502 (0-indexed 2501):
# Old: '                <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(
# New: '                <h3 style="margin: 0;">\u2696 Office Requisition List (' + str(len(
# Wait, the emoji is 📋 which is U+1F4CB, not U+2696 (which is ⚖️)

# Let me just use a placeholder or replace the triple-quote issue differently.

# Actually, I think the cleanest approach is:
# Use """ for the outer triple quotes and ensure no """ appears inside
# But the file currently uses ''' 

# Let me try a different approach: just replace the inner ''' with something safe
# The line has: (''' + str(len(requisitions)) + ''' 
# We can change it to: (\"\"\" + str(len(requisitions)) + \"\"\" if we change outer to """
# Or keep ''' and change inner to something like: ' + chr(39) + chr(39) + chr(39) + '

# Hmm, let me just look at what other people do. The common pattern is:
# content_area += '''
# ... content with ''' escaped as \'\'\' or avoided ...
# '''

# OK, let me just take the pragmatic approach: replace the inner triple quotes with regular double quotes
# or just use string concatenation to avoid the issue.

# New line 2502:
lines[2501] = '                <h3 style="margin: 0;">\\U0001f4cb Office Requisition List (' + str(len(requisitions)) + ')</h3>'
# Wait, that changes the logic. Let me look at what the original intended.

# Actually, re-reading the original lines:
# Line 2502: '                <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(requisitions)) + '''</h3>'
# This is: h3 tag with emoji, then ' + str(len(requisitions)) + ' (the count), then closing h3
# The ''' appears twice: opening and closing the str() call's argument? No, it's just literal ''' text in the HTML.

# Wait, I need to reconsider. In the original Python file, this line was valid Python because
# the ''' was just part of the string value, not string delimiters. The whole HTML block was
# outside any string (bare HTML). So the ''' was literal characters in the output.

# Now that we're wrapping everything in content_area += '''...''', those literal ''' characters
# become Python string delimiters, which breaks things.

# The fix: we need to either:
# 1. Escape the inner ''' as \'\'\' 
# 2. Use a different string construction

# Let me escape them. In Python, inside a ''' string, to get a literal ''', you write \'\'\'.
# But the file needs to contain the literal characters \ \' \' \' or just the right escape.

# Actually, the simplest: just replace the inner ''' with something that doesn't conflict.
# Since the ''' is used to delimit the str() function call's argument representation,
# we can just change the code structure.

# New approach: change the h3 line to not use ''' at all
# Replace: '                <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(requisitions)) + '''</h3>'
# With: '                <h3 style="margin: 0;">📋 Office Requisition List ' + str(len(requisitions)) + '</h3>'
# And remove the ''' since they were just being used as string delimiters in the original bare HTML.

# But wait, the original had ''' around the str() part... Let me re-examine.
# The original: <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(requisitions)) + '''</h3>
# This produces: <h3 style="margin: 0;">📋 Office Requisition List (5)</h3>
# The ''' before and after str(len(requisitions)) are just literal text being concatenated.
# They're not Python string delimiters because the whole block was bare HTML.

# So to fix this for the triple-quoted string wrapper, we just need to remove those literal ''' 
# or replace them with something that doesn't close the outer string.

# Let me just remove the inner ''':
lines[2501] = '                <h3 style="margin: 0;">\\U0001f4cb Office Requisition List (' + str(len(requisitions)) + ')</h3>\\n'
# Actually let me be more careful about the exact content.

# Let me just check what the current lines look like and fix them one by one
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    current = f.read()

print()
print('Current line 2502 content:')
# Find the h3 line
import re
match = re.search(r'<h3 style="margin: 0;">.*?</h3>', current)
if match:
    print(match.group()[:100])

# Let me just take a completely different approach.
# I'll rewrite the entire requisitions panel section properly.

print('\\nTaking fresh approach...')

# Read the file
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# The section we need to replace is from line 2500 to line 2526 (or wherever the closing </div> is)
# Let me find the exact boundaries

# Actually, let me just start fresh and write the correct section.
# The section should be wrapped in content_area += ''' ... '''

# Find the start: '        content_area +</div>\'\'\'> (line 2500)
# Find the end: '        </div>\\'\\'\\'\\n' (line 2526)

# Let me just replace the whole block from line 2500 to line 2526

# New block:
new_block = """        content_area +</div>'''<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">
                <h3 style="margin: 0;">📋 Office Requisition List (' + str(len(requisitions)) + ')</h3>
                <div>''' + req_bulk_btn + '''</div>
            </div>
            <form id="bulkDeleteReqForm" action="/bulk_delete_requisitions" method="POST">
                <table>
                    <thead>
                        <tr>
                            <th style="width: 30px; text-align: center;"><input type="checkbox" id="selectAllReq" onclick="toggleSelectAll(this, 'req-checkbox', 'bulkDeleteReqBtn')"></th>
                            <th>ID</th>
                            <th>Employee</th>
                            <th>Request Type</th>
                            <th>Details</th>
                            <th>Status</th>
                            <th style="text-align: right;">Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        ''' + req_rows + '''
                    </tbody>
                </table>
            </form>
        </div>'''
"""

# Wait, the triple quotes in the new_block are confusing me again.

# OK let me be extremely literal. In the Python source file, we need:
# Line 2500: some text that starts a triple-quoted string
# Lines 2501-xxx: content of the string (can contain anything except the closing ''')
# Last line: closing '''

# The issue is that the content itself contains ''' characters (from the original code).
# We need to either:
# 1. Remove those inner ''' from the content
# 2. Escape them

# Let me just remove the inner ''' from the h3 line specifically.

# Find and replace the inner ''' in the h3 line
old_h3 = "<h3 style=\"margin: 0;\">📋 Office Requisition List (''' + str(len(requisitions)) + '''</h3>"
new_h3 = "<h3 style=\"margin: 0;\">📋 Office Requisition List (' + str(len(requisitions)) + ')</h3>"

content = content.replace(old_h3, new_h3)
print('Replaced inner triple-quotes in h3 line')

# Now wrap the whole panel in content_area += '''...'''
# First, make sure line 2500 starts the string
old_start = "        <div class=\"panel\">"
new_start = "        content_area +</div>'''"
# Wait, this is getting circular.

# Let me just start completely over with Fix 3.

# The correct approach based on the task description:
# "wrap requisitions panel (lines 2500-2526) - bare <div class="panel"> outside any content_area += '''...''' wrapper"

# So the fix is:
# 1. Line 2500: change from <div class="panel"> to content_area += '''<div class="panel">
# 2. Lines 2501-2526: the HTML content, now inside the triple-quoted string
# 3. Fix checkbox onclick (remove if perm fragment)
# 4. Fix orphan <input type="hidden"> indentation

# The inner ''' in the h3 line needs to be handled. Since the original had ''' as literal text,
# and we're now putting it inside a triple-quoted string, we need to either:
# a) Remove the inner ''' (they were just literal text anyway)
# b) Escape them as \'\'\'

# Let me go with option (a) - remove the inner ''' since they were just concatenation markers.

# Let me re-read the current state and fix it properly.

print("Let me just rewrite the fix3 script properly.")