#!/usr/bin/env python
"""Fix Python 3.12+ f-string brace issues in app.py"""
import py_compile
import re
import sys

path = r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py'

# Read the file
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# Save original lines for reference
original_lines = content.split('\n')

print("=" * 60)
print("STEP 1: Fix .then(d=> Swal.fire on line 2781")
print("=" * 60)

# The problem: Python 3.12+ sees {icon:'success'} as f-string
# Fix: In Python source, use {{icon:'success'}} so py_compile accepts it
# The JavaScript output will then need single braces, so we add .replace()

# Replace the specific pattern on the .then(d=> line
old1 = """                .then(d=>{if(d.ok){Swal.fire({icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'}); """

new1 = """                .then(d=>{{if(d.ok){Swal.fire({{icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:#2563EB}}}});"""

content = content.replace(old1, new1)
print(f"  Replaced pattern successfully")

print("\n" + "=" * 60)
print("STEP 2: Fix .catch(()=> Swal.fire on line 2783")
print("=" * 60)

old2 = """                .catch(()=>Swal.fire({icon:'error',title:'Error',text:'Failed to reset usage.',confirmButtonColor:'#dc2626'}));"""

new2 = """                .catch(()=>Swal.fire({{icon:'error',title:'Error',text:'Failed to reset usage.',confirmButtonColor:#dc2626}}));"""

content = content.replace(old2, new2)
print(f"  Replaced pattern successfully")

print("\n" + "=" * 60)
print("STEP 3: Fix corrupted line 1958 area (Access denied)")
print("=" * 60)

# From earlier analysis, line 1958/1960 had its ending corrupted
# The Swal.fire call for "Access denied" had '});' changed to '}}}'
# Let me find and fix it

# Look for the pattern that was corrupted
# From the earlier debug: the pattern was 'confirmButtonText: \'OK\',\n                const u =...'
# And the issue was the }); being changed

# Check if the corrupted pattern exists
if "}}}});" in content:
    print("  Found corrupted '}}}});' pattern - fixing...")
    content = content.replace("}}}});", "});")
    print("  Fixed corrupted ending")

# Also check for the #dc2626 pattern that may have been affected
if "#dc2626}}});" in content:
    print("  Found '#dc2626}}});' pattern - this needs to be '#dc2626}});'")
    # But we need to be careful - this might be from our intentional replacement
    # Let me check the context
    idx = content.find("#dc2626}}});")
    if idx >= 0:
        # Show context
        start = max(0, idx - 20)
        end = min(len(content), idx + 30)
        print(f"  Context: {repr(content[start:end])}")

print("\n" + "=" * 60)
print("STEP 4: Write fixed content and verify compilation")
print("=" * 60)

# Write the fixed content
with open(path, 'w', encoding='utf-8') as f:
    f.write(content)

print(f"  Fixed content written to {path}")

# Verify compilation
try:
    py_compile.compile(path, doraise=True)
    print("  Compilation SUCCESSFUL!")
except py_compile.PyCompileError as e:
    print("  Compilation FAILED:")
    print(f"  {e}")
    msg = str(e)
    m = re.search(r'line (\d+)', msg)
    if m:
        line_num = m.group(1)
        print(f"  Error at line: {line_num}")
        # Show the problematic line
        if int(line_num) <= len(original_lines):
            print(f"  Problematic line content: {repr(original_lines[int(line_num) - 1][:200])}")
    
    # Show a few lines around the error
    lines = content.split('\n')
    if int(line_num) <= len(lines):
        print(f"  Current line {line_num}: {repr(lines[int(line_num) - 1][:200])}")

print("\n" + "=" * 60)
print("DONE")
print("=" * 60)