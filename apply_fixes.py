#!/usr/bin/env python
# Apply fixes to app.py: add employees tab and ai_slide tab to the content_area if/elif chain

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    lines = f.readlines()

# The structure around lines 2028-2031:
# 2028: "            cat_labels, cat_data = ['--'], [0]"
# 2029: '        if not bv_labels:'
# 2030: "            bv_labels, bv_budget, bv_expense = ['--'], [0], [0]"
# 2031: "        content_area = '''"

# We need to insert the employees elif block after line 2030 (index 2030),
# and before line 2031 (index 2030).

# The employees elif should be at 8 spaces indent (same as if not bv_labels:)
# Its body (emp_rows) at 12 spaces, and then content_area = ''' should be at 12 spaces too,
# but currently content_area = ''' is at 8 spaces inside the overview elif.

# Actually, looking at the original structure more carefully:
# Line 2029: '        if not bv_labels:'  (8 spaces)
# Line 2030: "            bv_labels, bv_budget, bv_expense = ['--'], [0], [0]"  (12 spaces - inside the if)
# Line 2031: "        content_area = '''"  (8 spaces - inside the if/elif, after the if block)

# Wait, that doesn't make sense. Let me re-examine the indentation:
# 2029 has 8 leading spaces -> it's inside the elif tab == 'overview': block (4 spaces + 4 more)
# 2030 has 12 leading spaces -> inside the if not bv_labels: block (8 spaces + 4 more)
# 2031 has 8 leading spaces -> back inside the elif block but outside the if

# So the structure is:
#     elif tab == 'overview':  (4 spaces)
#         # Budget/expense mapped... (8 spaces)
#         if not bv_labels:  (8 spaces)
#             bv_labels...  (12 spaces)
#         content_area = '''  (8 spaces - after the if block, still inside elif)
#       <div...  (6 spaces - inside the triple-quoted string)

# So to add employees elif, I need to insert it after line 2030 (12 spaces indent if line,
# but at 8 spaces to be inside the elif but after the if).

# Actually, looking more carefully: the if not bv_labels: is at 8 spaces indent.
# Its body (bv_labels assignment) is at 12 spaces.
# After the if block ends, we're back at 8 spaces for content_area = '''.

# So the structure should be:
#     elif tab == 'overview':  (4 spaces)
#         ... variable declarations at 8 spaces ...
#         if not bv_labels:  (8 spaces)
#             bv_labels...  (12 spaces)
#         [elif tab == 'employees': should go HERE at 8 spaces - after the if block]
#             emp_rows = '''... (12 spaces)
#         content_area = '''  (8 spaces - this was after the if, now needs to be after employees elif)
#       <div...  (6 spaces - inside the string)

# Wait, but currently content_area = ''' is at 8 spaces and the dashboard HTML is inside it.
# If I add employees elif at 8 spaces after the if block, then content_area = ''' will be at 8 spaces
# but inside the employees elif? No - I need to think about this differently.

# Let me look at what the actual app.py structure is after my earlier (broken) attempt.
# The key insight from the backup is:
# - The if/elif chain builds content_area
# - Each tab (overview, employees, etc.) has its own content_area assignment
# - The final content_area value is used in the template

# From the backup analysis, the structure has:
# if _denied: content_area = 'access denied'
# elif tab == 'overview': [build overview variables] content_area = '''<dashboard HTML>'''
# (no elif employees in backup - employees is handled differently)
# elif tab == 'requisitions': [build requisitions]

# So I need to add:
# elif tab == 'employees': [build employees HTML] content_area = '''<employees HTML>'''
# AND
# elif tab == 'ai_slide': [build ai slide HTML] content_area = '''<ai slide HTML>'''

# The trick is that content_area = ''' appears INSIDE each elif block,
# and each one overrides the value for that tab.

# So the correct structure after my fix should be:
# if _denied: content_area = 'access denied'
# elif tab == 'overview': [overview vars] content_area = '''<overview HTML>'''
# elif tab == 'employees': [employees vars] content_area = '''<employees HTML>'''
# elif tab == 'ai_slide': [ai slide vars] content_area = '''<ai slide HTML>'''
# elif tab == 'requisitions': [req vars] content_area = '''<req HTML>'''

# Currently in the broken app.py, there's no elif employees, and the content_area = ''' 
# at line 2031 only handles the overview case (and falls through to employees/ai_slide as blank).

# Let me just insert the employees elif block with its own content_area = ''' and employees HTML,
# then insert the ai_slide elif block similarly.

# First, let me insert the employees elif after line 2030 (which is "            bv_labels..." at 12 spaces)
# I'll insert at index 2031 (after line 2030), so the new structure becomes:
# Line 2030: "            bv_labels..." (12 spaces - inside if not bv_labels)
# Line 2031: "        elif tab == 'employees':" (8 spaces - after if block, inside elif)
# Line 2032: "            emp_rows = '''" (12 spaces - inside employees elif)
# Line 2033-2047: employees table rows (14-16 spaces)
# Line 2048: "            content_area = '''" (12 spaces - inside employees elif, employees HTML)
# Line 2049+: dashboard HTML (but this should be employees HTML now)

# Wait, that would overwrite the dashboard content. I need to be more careful.

# The correct approach: 
# Each elif tab block builds its own content_area string.
# So for the employees elif, I need:
#     elif tab == 'employees':
#         [build emp_rows variable]
#         content_area = '''<employees HTML using emp_rows>'''
# 
# And for the overview, the existing content_area = ''' at what was line 2031 should remain,
# but now it's inside the overview elif (which starts at line 2003 at 4 spaces).

# So the structure should be:
# Line 2003:     elif tab == 'overview':  (4 spaces)
# Line 2010-2030: build overview variables (8 spaces)
# Line 2031:     content_area = '''  (8 spaces - inside overview elif, AFTER the if not bv_labels:)
# Line 2032-2127: dashboard HTML inside the string (6-8 spaces)
# Line 2127: '''  (closes the string)
# Line 2128:     elif tab == 'employees':  (4 spaces)  <-- INSERT HERE
# Line 2129-?: build employees variables (8 spaces)
# Line ?-?: content_area = '''  (8 spaces - inside employees elif)
# Line ?-?: employees HTML (6 spaces)
# Line ?-?: '''  (closes)
# Line ?:     elif tab == 'ai_slide':  (4 spaces)  <-- INSERT HERE
# Line ?:-?: build ai_slide variables
# Line ?-?: content_area = '''  (8 spaces - inside ai_slide elif)
# Line ?-?: ai_slide HTML
# Line ?-?: '''
# Line ?:     elif tab == 'requisitions':  (4 spaces)  <-- already exists

# So I need to INSERT the employees elif AFTER line 2127 (the closing ''') and BEFORE line 2128 (elif requisitions).
# And insert the ai_slide elif AFTER the employees elif block and BEFORE the requisitions elif.

# Let me find the exact line numbers in the current file.

print("Looking for content_area closing...")

# Find the first ''' that closes the content_area string
for i in range(len(lines)):
    line = lines[i]
    if \"\"\"\" in line and i > 2030:  # looking for closing triple quote
        # Count occurrences
        quotes = line.count(\"'\")
        print(f'Line {i+1}: {line[:80]} quote_count={quotes}')
        if i > 2100:
            break

# Actually, let me just find line 2127 where '''+ script starts
for i in range(2120, 2140):
    if i < len(lines):
        line = lines[i].rstrip('\n')
        print(f'Line {i+1}: {line[:80]}')"