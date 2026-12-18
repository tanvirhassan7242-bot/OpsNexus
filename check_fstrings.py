import re

with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    content = f.read()

# Find all f-strings by looking for { that start f-string expressions
# A simple approach: look for lines with {} that aren't inside strings
# Actually, let's just check if there are any f-strings by searching for the pattern

# Let me just try compiling and see the error
import py_compile
try:
    py_compile.compile(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', doraise=True)
    print("Compilation successful!")
except py_compile.PyCompileError as e:
    print("Compilation error:", e)
    # Extract line number
    import re
    m = re.search(r'line (\d+)', e.args[0] if e.args else '')
    if m:
        print("Error at line:", m.group(1))
