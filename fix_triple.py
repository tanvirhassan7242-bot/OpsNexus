#!/usr/bin/env python3
with open('E:\\My Data Base My Work\\OPS Nexus-project\\app.py', 'r') as f:
    lines = f.readlines()

# Line 2037 (0-indexed 2037) is the </script> line inside content_area
# We need to add ''' after it to close the triple-quote
# Then line 2038 should be the elif tab line

script_end_idx = 2037  # 0-indexed, line 2038 in 1-indexed

# Add ''' after the </script> line
lines[script_end_idx] = lines[script_end_idx].rstrip() + "'''\n"

# The next line (index script_end_idx + 1, originally line 2039) was 'elif tab == 'ai_slide':'
# But now it's shifted. Let's verify and make sure structure is correct.

with open('E:\\My Data Base My Work\\OPS Nexus-project\\app.py', 'w') as f:
    f.writelines(lines)

print('Fixed triple-quote wrapper. Lines count:', len(lines))
# Show relevant lines
for i in range(2035, min(2045, len(lines))):
    print(f'{i+1}: {lines[i][:120]}', end='')