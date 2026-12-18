with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    content = f.read()

old_pattern = ".then(d=>{if(d.ok){Swal.fire({icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'});"

# The fix: escape the opening braces for Python f-string
# JavaScript: .then(d=>{if(d.ok){Swal.fire({icon:'success',...
# Python output: .then(d=>{{if(d.ok}}{{Swal.fire({icon:'success',...
# But the inner {icon:...} also needs escaping...
# Let me think about this more carefully.

# In Python f-string, {{ produces a literal { and }} produces a literal }
# So if we write: .then(d=>{{if(d.ok}}{{Swal.fire({icon:'success',...
# Python will output: .then(d=>{if(d.ok){Swal.fire({icon:'success',...
# Wait, that's what we had before! That's the problem.

# The issue is that Python f-string sees the first { and tries to find matching }
# Actually no - in a regular string (not f-string), { and } are just literal characters.
# But this file uses f-strings somewhere...

# Let me check: is this file using f-strings extensively?
# The error said "f-string: expecting a valid expression after '{'" at line 2781
# This means somewhere in the file, there's an f-string that contains this JavaScript code.

# Let me check if the file has f-strings by looking for {expression} patterns
# Actually, the simplest fix: just replace the entire section that has the f-string issue
# with a non-f-string version, or escape all braces.

# Actually, I think the real issue is that the Python source file contains JavaScript code
# that has curly braces, and Python is parsing the whole file as code.
# But .py files are only parsed for Python code; the JavaScript is just string content.

# Wait - let me re-read the error. The error is from py_compile, which compiles the Python file.
# The error is at line 2781: .then(d=>{if(d.ok){Swal.fire({icon:'success',...
# Python is seeing the { as an f-string delimiter.

# But this line is inside a <script> tag string that's assigned to a variable.
# The question is: is this string an f-string or a regular string?

# Let me check the context around line 2781
print("Checking context...")
with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    lines = f.readlines()
    # Print lines 2778-2798
    for i in range(2777, 2799):
        if i < len(lines):
            print(f'{i+1}: {lines[i][:150]}')
