#!/usr/bin/env python3
# Fix the banner: remove settings-extra div by replacing specific lines

with open('app.py', 'r') as f:
    lines = f.readlines()

# We need to replace lines 3338-3351 (1-indexed) which is indices 3337-3350 (0-indexed)
# Old lines 3338-3351:
# 3338: "        content_area=f'''<style>\n"
# 3339: '        .settings-form{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:26px;max-width:900px;box-shadow:0 1px 3px rgba(0,0,0,.04)}}\n'
# 3340: '        .settings-form h3{{margin:0 0 22px;color:#1e293b;font-size:20px}}\n'
# 3341: '        .setting-field{{margin-bottom:18px}}\n'
# 3342: '        .setting-field>label{{display:block;font-size:13px;font-weight:600;margin-bottom:7px;color:#334155}}\n'
# 3343: '        .setting-field input:not([type=checkbox]),.setting-field textarea{{width:100%;padding:11px 12px;border:1px solid #cbd5e1;border-radius:7px;background:#fff}}\n'
# 3344: '        .settings-extra{{margin-top:18px;font-size:13px}}\n'
# 3345: '        @media(max-width:800px){{.settings-form{{padding:18px}}}}\n'
# 3346: '        </style>\n'
# 3347: '        <div class="settings-form">\n'
# 3348: '            <h3>{esc(section[1])}</h3>\n'
# 3349: '            <form method="POST" action="/save_settings?section={section[0]}">{fields}<button type="submit">Save Changes</button></form>\n'
# 3350: '            <div class="settings-extra">{extra}</div>\n'
# 3351: "        </div>'''\n"

# New lines 3338-3347 (shortened by 4 lines - removing the settings-extra div):
# 3338: "        content_area=f'''<style>\n"
# 3339: '        .settings-form{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:26px;max-width:900px;box-shadow:0 1px 3px rgba(0,0,0,.04)}}\n'
# 3340: '        .settings-form h3{{margin:0 0 22px;color:#1e293b;font-size:20px}}\n'
# 3341: '        .setting-field{{margin-bottom:18px}}\n'
# 3342: '        .setting-field>label{{display:block;font-size:13px;font-weight:600;margin-bottom:7px;color:#334155}}\n'
# 3343: '        .setting-field input:not([type=checkbox]),.setting-field textarea{{width:100%;padding:11px 12px;border:1px solid #cbd5e1;border-radius:7px;background:#fff}}\n'
# 3344: '        @media(max-width:800px){{.settings-form{{padding:18px}}}}\n'
# 3345: '        </style>\n'
# 3346: '        <div class="settings-form">\n'
# 3347: '            <h3>{esc(section[1])}</h3>\n'
# 3348: '            <form method="POST" action="/save_settings?section={section[0]}">{fields}<button type="submit">Save Changes</button></form>\n'

# Replace lines 3338 through 3351 (0-indexed: 3337 through 3350) with new shorter version
# old_lines indices 3337-3350 (14 lines) -> new lines 3338-3348 (11 lines)

old_segment = lines[3337:3351]  # indices 3337-3350 inclusive = 14 lines
new_segment = [
    '        content_area=f'''<style>\n',
    '        .settings-form{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:26px;max-width:900px;box-shadow:0 1px 3px rgba(0,0,0,.04)}}\n',
    '        .settings-form h3{{margin:0 0 22px;color:#1e293b;font-size:20px}}\n',
    '        .setting-field{{margin-bottom:18px}}\n',
    '        .setting-field>label{{display:block;font-size:13px;font-weight:600;margin-bottom:7px;color:#334155}}\n',
    '        .setting-field input:not([type=checkbox]),.setting-field textarea{{width:100%;padding:11px 12px;border:1px solid #cbd5e1;border-radius:7px;background:#fff}}\n',
    '        @media(max-width:800px){{.settings-form{{padding:18px}}}}\n',
    '        </style>\n',
    '        <div class="settings-form">\n',
    '            <h3>{esc(section[1])}</h3>\n',
    '            <form method="POST" action="/save_settings?section={section[0]}">{fields}<button type="submit">Save Changes</button></form>\n',
]

# Replace
new_lines = lines[:3337] + new_segment + lines[3351:]

with open('app.py', 'w') as f:
    f.writelines(new_lines)

print(f"✓ Replaced {len(old_segment)} lines with {len(new_segment)} lines")
print(f"✓ Removed .settings-extra div from settings form")

# Verify
if 'settings-extra' not in ''.join(new_lines):
    print("✓ 'settings-extra' removed from the modified segment")
else:
    print("✗ 'settings-extra' still present")
