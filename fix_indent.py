#!/usr/bin/env python3
with open('E:\\My Data Base My Work\\OPS Nexus-project\\app.py', 'r') as f:
    lines = f.readlines()

# Line 2039 (0-indexed 2038) has leading whitespace that makes it look indented
# We need to remove the leading spaces so it's at module level
idx = 2038  # 0-indexed
line = lines[idx]
print(f"Line {idx+1} before: {repr(line[:80])}")

# Remove leading whitespace - this should be at module level, not indented
lines[idx] = line.lstrip(' \t') + '\n'
print(f"Line {idx+1} after: {repr(lines[idx][:80])}")

# Also need to make sure the closing ''' on line 2038 is proper
# Line 2038 (0-indexed 2037) should end with ''' to close the triple quote from line 2027
# Let's check and fix if needed
idx2 = 2037
line2 = lines[idx2]
print(f"Line {idx2+1} before: {repr(line2[-20:])}")

# Ensure it ends with '''
if not line2.endswith("'''\\n"):
    # Add ''' if not present
    lines[idx2] = line2.rstrip() + "'''\n"
    print(f"Line {idx2+1} fixed to end with '''")

with open('E:\\My Data Base My Work\\OPS Nexus-project\\app.py', 'w') as f:
    f.writelines(lines)

print('Fixed indentation')

# Verify the fix
for i in range(2035, min(2045, len(lines))):
    print(f'{i+1}: {lines[i][:100]}', end='')