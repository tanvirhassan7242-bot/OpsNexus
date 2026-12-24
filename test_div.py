#!/usr/bin/env python
# Apply Fix 3: wrap requisitions panel HTML in content_area += '''...''' and fix checkbox/hidden

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix 3a: Change the opening <div class="panel"> to content_area += wrapper
# The old line is exactly: '        <div class="panel">\n'
old_open = '        <div class="panel">\n'
new_open = '        content_area +</div>\'\'\'>\n'  # This won't work either

# Let me just use a simple replacement approach
# Replace the opening div line
lines = content.split('\n')
for i, line in enumerate(lines):
    if line == '        <div class="panel">':
        lines[i] = '        content_area +</div>\'\'\'>\n'  # Wrong, need to figure out
        break

# Actually, let me think about this differently.
# The line is:         <div class="panel">
# We want:         content_area += '''<div class="panel">
# So we just need to prepend '        content_area +'''+ ''' to the line

# Let me just do a string replace on the content
# old: '        <div class="panel">\n'
# new: '        content_area +</div>\'\'\'>\n'  # Can't do this in notebook

# OK let me use a different approach - write to a temp file
with open(r'E:\My Data Base My Work\OPS Nexus-project\temp_test.py', 'w') as f:
    f.write('''content = open(r"E:\\My Data Base My Work\\OPS Nexus-project\\app.py", "r", encoding="utf-8").read()

# Fix 3a: Replace the opening div
old_open = "        <div class=\\"panel\\">\\n"
new_open = "        content_area +</div>\'\'\'>\\n"  # This is getting messy

print("Testing string replacement...")
print("old_open repr:", repr(old_open))
print()

# Just try the simplest possible replacement
test = "hello <div class=\"panel\"> world"
result = test.replace('div class=\"panel\"', "content_area +'''+ '''div class=\"panel\"")
print("result:", result)
''')
print('temp written')