#!/usr/bin/env python
with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    content = f.read()

# Read the current state around line 2796-2798
lines = content.split('\n')
# Print lines 2794-2801 (0-indexed: 2793-2799)
for i in range(2793, 2800):
    if i < len(lines):
        print(f'{i+1}: {lines[i][:100]}')

print("\n--- Attempting replacement ---")

# The current line 2797 (index 2796) has single }
# We need to replace it with }}
# But we need to be careful about the exact text

# Find the exact text on the line with dailyUsage
target_line_idx = None
for i in range(2793, min(2800, len(lines))):
    if 'dailyUsage' in lines[i] and 'textContent' in lines[i]:
        target_line_idx = i
        break

if target_line_idx is not None:
    old_text = lines[target_line_idx]
    print(f"Found at line {target_line_idx+1}: {old_text[:100]}")
    
    # Replace the single } with }} at the end of the line
    # But only if it's a single } and not already }}
    if old_text.rstrip().endswith('};') and not old_text.rstrip().endswith('}}'):
        new_text = old_text.rstrip()[:-1] + '}}' + '\n'
        # Actually, let me just check the exact ending
        stripped = old_text.rstrip()
        if stripped.endswith('}') and not stripped.endswith('}}'):
            # Replace the last } with }}
            new_text = stripped[:-1] + '}}' + '\n' if not stripped.endswith('\n') else stripped[:-1] + '}}'
            # Better approach: just replace in the content string
            content = content.replace(old_text, old_text[:-1] + '}}', 1)
            with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', 'w') as f:
                f.write(content)
            print("Replaced single } with }} on the dailyUsage line")
        else:
            print("Line doesn't end with single } or already has }}")
    else:
        print("Line ending not as expected")
else:
    print("Could not find dailyUsage line")

# Now check compilation
import py_compile
try:
    py_compile.compile(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', doraise=True)
    print("\nCompilation SUCCESSFUL!")
except py_compile.PyCompileError as e:
    print("\nCompilation FAILED:")
    print(e)
