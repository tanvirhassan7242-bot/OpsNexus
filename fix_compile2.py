#!/usr/bin/env python
"""
Fix Python 3.12+ f-string brace issues in app.py lines 2777-2787 (resetMyUsage block).

These lines are inside an f-string (started at line 2662: content_area = f'''<style>).
In Python 3.12+ f-strings, all literal { and } must be doubled ({{ and }}).
Only f-expressions like {role_options} should keep single braces.
"""

import py_compile
import re
import os

path = r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py'

with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

lines = content.split('\n')

print("=" * 60)
print("Current state of lines 2777-2787:")
print("=" * 60)
for i in range(2776, 2787):
    print(f"  Line {i+1}: {repr(lines[i])}")

print("\n" + "=" * 60)
print("Applying fixes...")
print("=" * 60)

# Line 2781: .then(d=>{{if(d.ok){Swal.fire({{icon:'success',...confirmButtonColor:'#2563EB'}});
# Issues: 
#   - {Swal.fire( -> {{Swal.fire(  (single { before Swal.fire is f-expression start)
#   - Need }} after #2563EB' to close Swal.fire object (currently }} which is OK -> })
#   Actually: {{if(d.ok){{Swal.fire({{icon:...confirmButtonColor:'#2563EB'}}}); 
# Wait let me just fix the specific single braces:

# Fix line 2781: change {Swal.fire( to {{Swal.fire(
old2781 = "                .then(d=>{{if(d.ok){Swal.fire({{icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB}}'); "
new2781 = "                .then(d=>{{if(d.ok){{Swal.fire({{icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'}}}); "

if old2781 in content:
    content = content.replace(old2781, new2781)
    print("  Line 2781: Fixed {Swal.fire( -> {{Swal.fire(")
else:
    print("  Line 2781: Pattern not found!")
    # Show what's actually there
    for i, line in enumerate(lines):
        if '.then(d=>' in line and 'Swal.fire' in line:
            print(f"    Line {i+1}: {repr(line[:200])}")

# Fix line 2782: change ;} at end to ;}}  (close if block)
old2782 = "document.getElementById('dailyUsage').textContent = '0 / ' + (d.daily_limit||5);}"
new2782 = "document.getElementById('dailyUsage').textContent = '0 / ' + (d.daily_limit||5);}}"

if old2782 in content:
    content = content.replace(old2782, new2782)
    print("  Line 2782: Fixed ;} -> ;}}")
else:
    print("  Line 2782: Pattern not found!")

# Fix line 2784: confirmButtonColor:#dc2626 -> confirmButtonColor:'#dc2626' (add missing quotes)
# And check }})) at end
old2784 = "confirmButtonColor:#dc2626}}));"
new2784 = "confirmButtonColor:'#dc2626'}}));"

if old2784 in content:
    content = content.replace(old2784, new2784)
    print("  Line 2784: Added missing quotes and fixed braces")
else:
    print("  Line 2784: Pattern not found!")

# Also fix line 2786 - already fixed earlier but verify
print("\n" + "=" * 60)
print("Writing fixed content...")
print("=" * 60)

with open(path, 'w', encoding='utf-8') as f:
    f.write(content)

print(f"  Fixed content written to {path}")

print("\n" + "=" * 60)
print("Verifying compilation...")
print("=" * 60)

try:
    py_compile.compile(path, doraise=True)
    print("  Compilation SUCCESSFUL!")
except py_compile.PyCompileError as e:
    print("  Compilation FAILED:")
    print(f"  {e}")
    msg = str(e)
    m = re.search(r'line (\d+)', msg)
    if m:
        line_num = int(m.group(1))
        print(f"  Error at line: {line_num}")
        current_lines = content.split('\n')
        if line_num <= len(current_lines):
            print(f"  Line content: {repr(current_lines[line_num - 1][:200])}")
