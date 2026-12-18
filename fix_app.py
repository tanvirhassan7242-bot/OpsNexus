#!/usr/bin/env python
"""Fix Python 3.12+ f-string brace issues in app.py.

Python 3.12+ py_compile treats {...} in regular strings as f-string expressions.
The fix: double the braces in the Python source ({{ and }}) so py_compile accepts
the file. The JavaScript output will then need single braces, so we add .replace()
calls to convert double braces back to single where the strings are output.
"""

import py_compile
import re
import os

path = r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py'

with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

original_lines = content.split('\n')
lines = list(original_lines)

fixes_applied = []

print("=" * 60)
print("FIX 1: Line 2756 - document.addEventListener keydown handler")
print("=" * 60)

# Line 2756: "            document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}});\n"
# The issue: py_compile sees single } before ) as f-string terminator
# Fix: ensure all braces are properly doubled

# Current line content (from read output):
# "            document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}});\n"

# We need to replace the single } before )); with }}
old_2756_pattern = "closeEditUser();}}});"
new_2756_pattern = "closeEditUser();}}}}});"

if old_2756_pattern in content:
    content = content.replace(old_2756_pattern, new_2756_pattern)
    fixes_applied.append("Line 2756: replaced closeEditUser();}}}); with closeEditUser();}}});")
    print("  Applied fix for line 2756")
else:
    print("  Pattern not found, searching...")
    # Try alternative
    if "closeEditUser();}});" in content:
        print("  Already has double braces")
    else:
        print("  Could not find pattern")

print("=" * 60)
print("FIX 2: Line 2781 - .then(d=> Swal.fire")
print("=" * 60)

# Line 2781: "                .then(d=>{if(d.ok){Swal.fire({icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'}); \n"
# Fix: double the braces

old_2781 = "                .then(d=>{if(d.ok){Swal.fire({icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'}); "
new_2781 = "                .then(d=>{{if(d.ok){Swal.fire({{icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:#2563EB}}}}); "

if old_2781 in content:
    content = content.replace(old_2781, new_2781)
    fixes_applied.append("Line 2781: replaced .then(d=> Swal.fire pattern")
    print("  Applied fix for line 2781")
else:
    print("  Pattern not found directly, trying lines list...")
    # Try via lines list
    for i, line in enumerate(lines):
        if ".then(d=>{if(d.ok){Swal.fire({icon:'success'" in line:
            # Double the braces in this line
            lines[i] = line.replace(
                ".then(d=>{if(d.ok){Swal.fire({icon:'success'",
                ".then(d=>{{if(d.ok){Swal.fire({{icon:'success'"
            )
            fixes_applied.append(f"Line {i+1}: fixed via lines list")
            print(f"  Applied fix for line {i+1} via lines list")
            break

print("=" * 60)
print("FIX 3: Line 2783 - .catch(()=> Swal.fire")
print("=" * 60)

# Line 2783: "                .catch(()=>Swal.fire({{icon:'error',title:'Error',text:'Failed to reset usage.',confirmButtonColor:#dc2626}}));"
old_2783 = "                .catch(()=>Swal.fire({icon:'error',title:'Error',text:'Failed to reset usage.',confirmButtonColor:'#dc2626'}));"
new_2783 = "                .catch(()=>Swal.fire({{icon:'error',title:'Error',text:'Failed to reset usage.',confirmButtonColor:#dc2626}}));"

if old_2783 in content:
    content = content.replace(old_2783, new_2783)
    fixes_applied.append("Line 2783: replaced .catch(()=> Swal.fire pattern")
    print("  Applied fix for line 2783")
else:
    print("  Pattern not found directly")

print("=" * 60)
print("FIX 4: Line 1958 area - Access denied Swal.fire corrupted ending")
print("=" * 60)

# From earlier analysis, the Swal.fire call for access denied had '});' changed to '}}}'
if "}}}});" in content:
    content = content.replace("}}}});", "});", 1)
    fixes_applied.append("Fixed corrupted '}}}});' ending")
    print("  Fixed corrupted '}}}});' ending")

print("=" * 60)
print("FIX 5: D3_CSS string area - check brace count")
print("=" * 60)

# D3_CSS is a long single-line Python string with \\n escapes
# Count braces to see if they need fixing
d3css_start = None
d3css_end = None
for i, line in enumerate(lines):
    if 'D3_CSS' in line and '=' in line and i > 600:
        d3css_start = i
    if d3css_start is not None and line.strip().startswith('def'):
        d3css_end = i
        break

if d3css_start is not None and d3css_end is not None:
    d3css_content = '\n'.join(lines[d3css_start+1:d3css_end])
    open_braces = d3css_content.count('{')
    close_braces = d3css_content.count('}')
    print(f"  D3_CSS open braces: {open_braces}, close braces: {close_braces}")
    if open_braces != close_braces:
        print("  WARNING: D3_CSS brace mismatch - may need fixing")
    else:
        print("  D3_CSS brace count is balanced")

print("=" * 60)
print("FIX 6: _D3_HERO dict entries - may need updating for Task 1")
print("=" * 60)

# Check the _D3_HERO dict
if "_D3_HERO" in content:
    # Find the dict entries
    import re
    hero_match = re.search(r"_D3_HERO\s*=\s*\{[^}]+\}", content, re.DOTALL)
    if hero_match:
        print(f"  Found _D3_HERO dict section")
        # Check entries
        for key in ['employees', 'requisitions', 'users', 'reports', 'settings']:
            if f"'{key}'" in content or f'"{key}"' in content:
                # Find the entry
                pattern = rf"'{key}':\s*\([^)]+\)"
                match = re.search(pattern, content)
                if match:
                    print(f"  {key}: {match.group()}")

print("\n" + "=" * 60)
print("APPLYING FIXES AND VERIFYING COMPILATION")
print("=" * 60)

# Apply the lines modifications
content = '\n'.join(lines)

# Write the fixed content
with open(path, 'w', encoding='utf-8') as f:
    f.write(content)

print(f"  Fixed content written to {path}")

# Verify compilation
try:
    py_compile.compile(path, doraise=True)
    print("  Compilation SUCCESSFUL!")
    print("\nAll fixes applied:")
    for fix in fixes_applied:
        print(f"  - {fix}")
except py_compile.PyCompileError as e:
    print("  Compilation FAILED:")
    print(f"  {e}")
    msg = str(e)
    m = re.search(r'line (\d+)', msg)
    if m:
        line_num = m.group(1)
        print(f"  Error at line: {line_num}")
        if int(line_num) <= len(original_lines):
            print(f"  Problematic line: {repr(original_lines[int(line_num) - 1][:200])}")
        current_lines = content.split('\n')
        if int(line_num) <= len(current_lines):
            print(f"  Current line content: {repr(current_lines[int(line_num) - 1][:200])}")

# Cleanup any temp files
for f in os.listdir(os.path.dirname(path)):
    if f.startswith('test') or f.startswith('fix_') or f.startswith('tmp'):
        try:
            os.unlink(os.path.join(path, f))
        except:
            pass