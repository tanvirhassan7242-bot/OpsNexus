#!/usr/bin/env python3
# Fix the banner: remove settings-extra div by replacing specific lines

with open('app.py', 'r') as f:
    lines = f.readlines()

# New shorter segment (11 lines) - removing the .settings-extra div
# Using explicit \n characters
new_segment = [
    '        content_area=f\\'\\'\\'<style>\\n',
    '        .settings-form{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:26px;max-width:900px;box-shadow:0 1px 3px rgba(0,0,0,.04)}\\n',
    '        .settings-form h3{margin:0 0 22px;color:#1e293b;font-size:20px}\\n',
    '        .setting-field{margin-bottom:18px}\\n',
    '        .setting-field>label{display:block;font-size:13px;font-weight:600;margin-bottom:7px;color:#334155}\\n',
    '        .setting-field input:not([type=checkbox]),.setting-field textarea{width:100%;padding:11px 12px;border:1px solid #cbd5e1;border-radius:7px;background:#fff}\\n',
    '        @media(max-width:800px){.settings-form{padding:18px}}\\n',
    '        </style>\\n',
    '        <div class="settings-form">\\n',
    '            <h3>{esc(section[1])}</h3>\\n',
    '            <form method="POST" action="/save_settings?section={section[0]}">{fields}<button type="submit">Save Changes</button></form>\\n',
]

# Replace lines 3338 through 3351 (1-indexed) = indices 3337 through 3350
old_segment = lines[3337:3351]  # 14 lines
print("Old segment has {} lines".format(len(old_segment)))

# Replace
new_lines = lines[:3337] + new_segment + lines[3351:]

with open('app.py', 'w') as f:
    f.writelines(new_lines)

print("Replaced {} lines with {} lines".format(len(old_segment), len(new_segment)))
print("Removed .settings-extra div from settings form")

# Verify
content_check = ''.join(new_lines)
if 'settings-extra' not in content_check:
    print("'settings-extra' removed from the modified segment")
else:
    print("'settings-extra' still present")
