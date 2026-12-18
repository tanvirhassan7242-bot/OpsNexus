#!/usr/bin/env python
import re

with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    content = f.read()

# The issue: Python f-string is seeing } as f-string closer
# We need to double ALL } that are part of the JavaScript .then() callback

# Let me find and replace the specific problematic patterns

# Pattern 1: The .then(d=>{{if(d.ok}}{{Swal.fire({{icon:'success',...}}); 
#            document.getElementById('dailyUsage').textContent = '0 / ' + (d.daily_limit||5);}
#            })
# Needs to become:
# .then(d=>{{if(d.ok}}{{Swal.fire({{icon:'success',...}}); 
#            document.getElementById('dailyUsage').textContent = '0 / ' + (d.daily_limit||5);}}
#            }})

# Let me just do targeted replacements based on what we know is there

# 1. Replace the dailyUsage line's single } with }}
old1 = "document.getElementById('dailyUsage').textContent = '0 / ' + (d.daily_limit||5);}"
new1 = "document.getElementById('dailyUsage').textContent = '0 / ' + (d.daily_limit||5);}}"
content = content.replace(old1, new1, 1)
print("Replaced 1: dailyUsage line } -> }}")

# 2. Replace the }) that closes .then() 
# The line after dailyUsage should be "})" - change to "}})"
old2 = "});"
new2 = "}});"
# But we need to be careful - there might be multiple });
# Let me check the context
if "});" in content:
    # Count occurrences
    count = content.count("};")
    print(f"Found {count} occurrences of };\")
    # Replace the first occurrence that's after the dailyUsage section
    # Actually, let me just replace all }) with }}) - no, that won't work
    # Let me be more surgical
    
    # Find the }) that's on the line after the .catch section
    # Look for the pattern: .catch(()=>Swal.fire...);}}
    # Actually, let me just try the simple replace
    content = content.replace(old2, new2, 1)  # Only replace first
    print("Replaced 2: first }) -> }})")

# 3. Check if there are other single } that need doubling
# Let me compile and see
import py_compile
try:
    py_compile.compile(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', doraise=True)
    print("\nCompilation SUCCESSFUL!")
except py_compile.PyCompileError as e:
    print("\nCompilation FAILED:")
    print(e)
    # Show the error line
    import re
    m = re.search(r'line (\d+)', e.args[0] if e.args else '')
    if m:
        print(f"Error at line: {m.group(1)}")
        # Read that line and fix it
        lines = content.split('\n')
        if int(m.group(1)) - 1 < len(lines):
            print(f"Problem line: {lines[int(m.group(1))-1][:100]}")

with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', 'w') as f:
    f.write(content)
