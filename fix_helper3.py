#!/usr/bin/env python
"""Fix Python 3.12+ f-string brace issues in app.py - Phase 3"""
import py_compile
import re

path = r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py'

with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

original_lines = content.split('\n')

print("=" * 60)
print("STEP 1: Fix line 2756 - keydown event listener")
print("=" * 60)

# The problematic line 2756:
# "            document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();));"
# 
# Python 3.12+ sees the single } after closeEditUser() as f-string end
# Fix: double the braces so py_compile accepts the file
# The JavaScript output will have single braces after .replace() is applied
#
# Current: ...{{if(e.key==='Escape'){{closeUserModal();closeEditUser();));
# Need:    ...{{{if(e.key==='Escape')}}{{closeUserModal();closeEditUser();}}});)
# 
# Actually, let me just try the minimal fix: replace the single } with }}

# From the line: ...closeUserModal();closeEditUser(););
# The } before ) needs to become }}

# But wait, the line already has {{ ... so maybe I need to look at this differently.

# Let me just try replacing the specific problematic substring
# The issue is: closeEditUser(););  - the } before ) is unescaped
# Change to: closeEditUser();}}); - double the }

# Actually, re-reading the line: "            document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();));"

# Let me break it down:
# - function(e) - function param
# - {{ - doubled open brace (outputs literal {)
# - if(e.key==='Escape') - f-string expression (this is where py_compile errors!)
# - Wait, no. The f-string expression would be {e.key... but we have {{ which escapes it
# 
# I'm getting confused. Let me just try the direct fix: replace the 
# single closing brace with double.

# Find the exact pattern
old_pattern = "closeEditUser();));"
print(f"Looking for: {repr(old_pattern)}")

new_pattern = "closeEditUser();}});"
print(f"Replacing with: {repr(new_pattern)}")

# But wait, the line has TWO {{ already. Let me check if replacing just this 
# part will work or if I need to adjust the {{ at the beginning too.

# Let me just try the replacement and see
idx = content.find(old_pattern)
print(f"Found at index: {idx}")

if idx >= 0:
    content = content.replace(old_pattern, new_pattern)
    print("Replaced successfully")
else:
    print("Pattern not found directly, trying alternative...")
    # Try with the full line context
    old_full = "function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();));"
    new_full = "function(e){{{if(e.key==='Escape')}}{{closeUserModal();closeEditUser();}}});"
    
    idx2 = content.find(old_full)
    print(f"Full pattern found at: {idx2}")
    
    if idx2 >= 0:
        content = content.replace(old_full, new_full)
        print("Full pattern replaced")
    else:
        # Try yet another pattern
        print("Trying yet another approach...")
        # Maybe the issue is just the lone } before ));
        # Let me search for }}); pattern
        idx3 = content.find("}});")
        print(f"Found }}); at: {idx3}")
        
        # idx4 = content.closeUserModal  # this won't work - removed bad line
        
# Actually, let me just try the simplest possible fix:
# Replace the single } that py_compile is complaining about

# From the error output earlier:
# "            document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser(););"
# The ^ points to a single } character

# Let me find and replace that specific }
# The pattern seems to be: ...closeEditUser();); where the } is before );

# Let me try replacing the entire line's brace section
print("\nAttempting fix...")

# The line content from read:
# "            document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();));"

# I need to change the }) at the end to }}) or similar
# Let me just try replacing the specific single } with }}

# Search for the pattern with single before ))
single_brace_pattern = "closeEditUser();));"
print(f"Searching for: {repr(single_brace_pattern)}")

# Try replacing just the single } with }}
# But I need to know exactly where it is

# Let me just do a string replace of the known pattern
content = content.replace(
    "closeEditUser();));",
    "closeEditUser();}});"
)

# Also need to fix the {{ at the beginning - change to {{{ and }}} 
# Actually, let me check if the current {{ are already doubled or not
# From the line: {{if(e.key==='Escape'){{ 
# These are already double braces. The issue is the SINGLE } after closeEditUser().

# Write the fixed content
with open(path, 'w', encoding='utf-8') as f:
    f.write(content)

print("\nVerifying compilation...")
try:
    py_compile.compile(path, doraise=True)
    print("Compilation SUCCESSFUL!")
except py_compile.PyCompileError as e:
    print("Compilation FAILED:")
    print(e)
    msg = str(e)
    m = re.search(r'line (\d+)', msg)
    if m:
        line_num = m.group(1)
        print(f"Error at line: {line_num}")
        if int(line_num) <= len(original_lines):
            print(f"Problematic line: {repr(original_lines[int(line_num) - 1][:200])}")