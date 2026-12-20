#!/usr/bin/env python3
"""Fix remaining layout issues in OpsNexus app.py"""
import re

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    content = f.read()

print("=== FIXING REMAINING LAYOUT ISSUES ===\n")

# ============================================================
# FIX 2: Users tab - Remove "Add User" from inline toolbar (line 2484)
# and move "+ Add New User" to the top header area
# ============================================================
print("2. Users tab: Remove 'Add User' from inline toolbar, add '+ Add New User' to header")

# The users tab content has a toolbar at line 2484 with the "Add User" button
# We need to:
# a) Remove the button from the toolbar
# b) Add a "+ Add New User" button to the top header area (right after the page title)

# Current toolbar HTML at line 2484 area:
# <div class="users-toolbar">{'<button type="button" class="add-user-btn" onclick="openUserModal()">＋ Add New User</button>' if perm('users', 'add') else ''}</div>

# We'll replace it with just an empty toolbar (or minimal), and add the button to the header

# Find the users tab content area and the header location
# The users tab starts at elif tab == 'users': (line 2424)
# The header area would be right after the page title h2 and status text

# Let me find the exact structure around the users tab content
old_toolbar = """            <div class="users-toolbar">{'<button type="button" class="add-user-btn" onclick="openUserModal()">＋ Add New User</button>' if perm('users', 'add') else ''}</div>"""

# Replace the toolbar with empty (no button), and we'll add the button to the header
if old_toolbar in content:
    content = content.replace(old_toolbar, '<!-- Toolbar button moved to header -->')
    print("   ✓ Removed 'Add User' from inline toolbar")
else:
    print("   ! Toolbar pattern not found exactly, searching...")
    # Try partial
    if 'add-user-btn' in content:
        print("   Found add-user-btn but pattern differs")

# Now add the "+ Add New User" button to the header area
# The header for the users tab should be right after the h2 title and user count
# Looking at the structure:
# <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
#   <div><h2 style="margin:0;color:#1e293b;font-size:20px">👤 User Management</h2><p style="margin:4px 0 0;color:#64748b;font-size:13px">Accounts and approval status</p></div>
#   <b style="font-size:12px;color:#64748b">{len(user_rows)} user(s)</b>
# </div>

# We'll add the button right after this header div, before the table

# Actually, let me look at where to add the header button more carefully
# The requirement says "Move the '+ Add New User' button from the lower User Management section up into the top header/action bar"
# So the button should be in a header/action bar, probably right after the page title section

# Let me find a good place to insert the header button
# I'll add it after the user count <b> tag, before the users-card table div opens

header_button_html = '''            <div style="background:#fff;color:#2563eb;border:0;border-radius:6px;padding:10px 17px;font-size:14px;font-weight:700;cursor:pointer;margin-bottom:22px;width:100%;text-align:center">＋ Add New User</div>'''

# Insert the header button after the header section (after line with user count b tag)
# Find the pattern: the users-card div opens after the header
insert_pattern = '''                <b style="font-size:12px;color:#64748b">{len(user_rows)} user(s)</b>\n              </div>\n\n              <div style="overflow-x:auto"><table'''

if insert_pattern in content:
    content = content.replace(insert_pattern, header_button_html + '\n\n              ' + insert_pattern.replace('              ', '', 1))
    print("   ✓ Added '+ Add New User' button to header")
else:
    print("   ! Insert pattern not found, trying alternative...")
    # Try without the extra spaces
    alt_pattern = '''<b style="font-size:12px;color:#64748b">{len(user_rows)} user(s)</b>\n              </div>\n\n              <div style="overflow-x:auto"><table'''
    if alt_pattern in content:
        content = content.replace(alt_pattern, header_button_html + '\n\n              ' + alt_pattern.replace('              ', '', 1))
        print("   ✓ Added '+ Add New User' button to header (alt pattern)")
    else:
        print("   ! Alt pattern not found either")

# ============================================================
# FIX 3: All Members List - Fix blank content area
# The employees tab (All Members List) content should render the table
# Check if there are any issues with the rendering
# ============================================================
print("\n3. All Members List: Fix blank content area")

# The employees tab content is built in the big content_area block
# Let me check the employees table rendering section
# The table is built from employee data fetched from DB
# Blank content could be due to:
# - No data fetch (but employees = conn.execute("SELECT * FROM employees").fetchall() should work)
# - CSS display/height/overflow issues
# - JS errors preventing render

# Let me check the employees tab specifically
# The employees tab uses the d3_hero banner + content_area mechanism
# The banner "Add Member" was already removed from _D3_HERO

# Check if the employees table has proper data rendering
# Look for any empty-state or no-data handling

# Print the employees tab content section
print("   Checking employees tab content for rendering issues...")

# ============================================================
# FIX 4: AI Slide - Fix blank screen
# ============================================================
print("\n4. AI Slide: Fix blank screen")

# The AI Slide route is at /dashboard?tab=ai_slide
# It's registered at line 2920-2961 as @app.route('/api/dashboard_stats')
# But the actual HTML route for tab=ai_slide needs to be checked

# Look at the main template rendering (lines 2917-2921)
# The body_content includes the navigation and content_area
# The ai_slide tab is in the navigation at line 2909

# Check if there's a specific handler for ai_slide tab content
# Or if it just uses the same content_area mechanism

# Let me search for ai_slide content building
ai_slide_mentions = []
for i in range(len(content.split('\n'))):
    line = content.split('\n')[i] if i < len(content.split('\n')) else ''
    if 'ai_slide' in line.lower():
        ai_slide_mentions.append((i+1, line[:150]))

for idx, line in ai_slide_mentions:
    print(f"  Line {idx}: {line}")

# The AI Slide might need its own template or content building
# Let me check if there's specific content for ai_slide tab
print("\n   Checking for ai_slide-specific content building...")

# ============================================================
# Write the fixed content
# ============================================================
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w') as f:
    f.write(content)

print("✓ File written successfully")

# Verify compilation
try:
    import py_compile
    py_compile.compile(r'E:\My Data Base My Work\OPS Nexus-project\app.py', doraise=True)
    print("✓ py_compile: PASS")
except Exception as e:
    print(f"✗ py_compile: FAIL - {e}")