#!/usr/bin/env python3
with open('app.py', 'r') as f:
    lines = f.readlines()

# Remove the .settings-extra CSS rule (line 3344, 0-indexed 3343)
# Replace it with empty/margin-adjusted version
# Actually, let's just remove the line entirely by reconstructing

# Remove line 3344 (1-indexed) = index 3343
# And remove line 3350 (1-indexed) = index 3349 (the <div class="settings-extra">...</div>)

# New line count: remove 2 lines, so new file will be 2 lines shorter

# Let's rebuild: keep everything except lines 3344 and 3350 (1-indexed)
# 0-indexed: remove indices 3343 and 3349

new_lines = []
for i, line in enumerate(lines):
    # Skip the .settings-extra CSS line (index 3343 = line 3344)
    if i == 3343:
        print(f"Skipping line {i+1}: {repr(line)}")
        continue
    # Skip the <div class="settings-extra"> line (index 3349 = line 3350)
    if i == 3349:
        print(f"Skipping line {i+1}: {repr(line)}")
        continue
    new_lines.append(line)

print(f"Original: {len(lines)} lines, New: {len(new_lines)} lines")

with open('app.py', 'w') as f:
    f.writelines(new_lines)

print("Done! Removed .settings-extra CSS and div")

# Verify
with open('app.py', 'r') as f:
    content = f.read()
    
if 'settings-extra' not in content:
    print("'settings-extra' no longer in file")
else:
    print("'settings-extra' still present, searching...")
    idx = content.find('settings-extra')
    print(f"Found at index {idx}: {repr(content[idx:idx+50])}")
