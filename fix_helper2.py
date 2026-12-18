#!/usr/bin/env python
"""Fix Python 3.12+ f-string brace issues in app.py - Phase 2"""
import py_compile
import re

path = r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py'

with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

original_lines = content.split('\n')

print("=" * 60)
print("STEP 1: Fix line 2756 - keydown event listener")
print("=" * 60)

# The problem: {{if(e.key==='Escape'){{ closeUserModal();closeEditUser();}}}
# Python 3.12+ sees the inner { and } as f-string
# Need to double the braces in Python source

# Current line 2756 (from error output):
# "            document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}}});"

# This has double {{ which py_compile accepts, but the inner }} needs to be tripled or handled
# Let me check what the original was and fix it

# The original should have been:
# document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}}});

# Wait, looking at the error: "single '}' is not allowed" at the position of the first }
# The line has: ...{{closeUserModal();closeEditUser();}});
# The issue is the } after closeEditUser() - Python sees it as f-string delimiter

# Let me look at what needs to change. The pattern has:
# {{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}}
# In Python 3.12+, each { needs to be {{ and each } needs to be }} for the string to be accepted
# But then the output would have double braces.

# Actually, I think the issue is different. Let me re-examine.

# The line content from the error:
# "            document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}}});"

# This has: {{if( and {{closeUserModal() and }}));
# Python sees the first { after Escape' as f-string start.

# The fix: double ALL braces in this line
# {{if(e.key==='Escape') -> {{if(e.key==='Escape') (already doubled?)
# Wait, looking more carefully: the line already has {{ which means the Python author 
# tried to double the braces. But there's still a single } somewhere that py_compile 
# is flagging.

# Let me just try replacing the entire problematic section

old_keydown = """document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}));"""

# Hmm, let me check the actual content
idx = content.find("document.addEventListener('keydown',function(e)")
if idx >= 0:
    # Show context
    start = max(0, idx - 50)
    end = min(len(content), idx + 150)
    print(f"Context: {repr(content[start:end])}")

# Let me try a different approach - just fix the specific line
# The issue line has mismatched brace doubling

# From the error, line 2756 has the problem. Let me find and fix it specifically.

# The pattern seems to be: function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}}
# Needs to become: function(e){{{if(e.key==='Escape')}}{{closeUserModal();closeEditUser();}}}
# Or something similar.

# Actually, let me just try to replace the entire line's brace pattern

# The current problematic pattern in the file:
# "function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}}});"

# Python 3.12+ f-string rules:
# - Each { must be escaped as {{ 
# - Each } must be escaped as }}
# But nested braces get complicated.

# Let me try: replace the specific line content

# Find the exact pattern and replace
pattern = "function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}}}"
replacement = "function(e){{{if(e.key==='Escape')}}{{closeUserModal();closeEditUser();}}}}"

idx = content.find(pattern)
if idx >= 0:
    print(f"Found pattern at index {idx}")
    content = content.replace(pattern, replacement)
    print("Replaced pattern")
else:
    print("Pattern not found, searching alternatives...")
    # Try another pattern
    pattern2 = "function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}});"
    idx2 = content.find(pattern2)
    if idx2 >= 0:
        print(f"Found alt pattern at {idx2}")
        replacement2 = "function(e){{{if(e.key==='Escape')}}{{closeUserModal();closeEditUser();}});"
        content = content.replace(pattern2, replacement2)
        print("Replaced alt pattern")
    else:
        print("Alt pattern not found either")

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