#!/usr/bin/env python
import re

with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    content = f.read()

# The exact problematic string from the file
# Line 2796: .then(d=>{if(d.ok){Swal.fire({icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'});
# 
# We need to double all braces: { becomes {{, } becomes }}
# 
# Original JS: .then(d=>{if(d.ok){Swal.fire({icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'});
# Target Python output: .then(d=>{if(d.ok){Swal.fire({icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'});
# 
# Wait, that's the same! The issue is that Python f-string sees the first { as start of expression.
# 
# The fix: in the Python source code, we need to write {{ to get a literal { in the output.
# So if we write: .then(d=>{{if(d.ok}}{{Swal.fire({{icon:'success',...
# Python will output: .then(d=>{if(d.ok){Swal.fire({icon:'success,...
# Which is exactly the JavaScript we want!
#
# BUT: the inner {icon:'success'} also has braces. If we double those too:
# .then(d=>{{if(d.ok}}{{Swal.fire({{icon:'success',title:'Usage reset',text:'...'...
# Python outputs: .then(d=>{if(d.ok){Swal.fire({icon:'success',title:'Usage reset',text:...
# Wait, the inner {icon:...} - Python would see {icon:'success' as an f-string expression.
# 'icon:' is not valid syntax, so it would error.
#
# Unless... Python f-strings only error on the FIRST unmatched/first { they encounter?
# Actually no, they scan through the string looking for { and }.
#
# Let me think about this differently. The JavaScript code is inside a regular Python string 
# (not an f-string). But py_compile is flagging it as an f-string error.
# 
# Wait - maybe the issue is that SOMEWHERE in the file, there's an actual f-string that 
# contains this JavaScript. Let me check if there are f-strings in the file.
#
# Actually, I think the real issue might be simpler. Let me look at what the file contains
# and find ALL f-strings.

# Quick approach: just double ALL curly braces in the specific section
# that contains the problematic code.

# Find the section around line 2796
import re

# Find .then(d=>{if(d.ok){Swal.fire
matches = list(re.finditer(r'\.then\(d=>\{if\(d\.ok\)\{Swal\.fire', content))
print(f"Found {len(matches)} match(es)")

if matches:
    m = matches[0]
    start = m.start()
    # Find a reasonable end boundary - until the next ; or )
    end = start + 100  # rough
    # Actually, let me find the end of this .then(...) call
    section = content[start:end]
    print("Section:", section[:200])
    
    # Try a different approach: just replace the specific known text
    # The exact text from the file at that location
    old_text = ".then(d=>{if(d.ok){Swal.fire({icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'});"
    
    # Replace with doubled braces
    new_text = ".then(d=>{{if(d.ok}}{{Swal.fire({{icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'}});"
    
    if old_text in content:
        content = content.replace(old_text, new_text)
        with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', 'w') as f:
            f.write(content)
        print("Replaced successfully!")
    else:
        print("old_text not found exactly")
        # Let's search for similar patterns
        for i, line in enumerate(content.split('\n')):
            if 'then(d=>{' in line and 'Swal.fire' in line:
                print(f"Line {i+1}: {line[:200]}")