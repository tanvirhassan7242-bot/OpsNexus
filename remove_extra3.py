#!/usr/bin/env python3
# Remove the .settings-extra div from the settings form

with open('app.py', 'r') as f:
    lines = f.readlines()

# Find and modify lines 3338-3351 (0-indexed: 3337-3350)
# We need to replace lines that contain the settings-extra div

new_lines = []
i = 0
while i < len(lines):
    line = lines[i]
    # Look for the .settings-extra line in the content_area f-string
    if i >= 3337 and i <= 3350:
        # These are the lines we want to modify
        if i == 3343:  # .setting-field input line
            # Keep this line but remove the settings-extra that follows
            # Actually, let's just replace lines 3338-3351
            pass
    new_lines.append(line)
    i += 1

# Actually, let's just rebuild the content_area section
# Lines 3338-3351 (0-indexed 3337-3350) contain:
# 3338: content_area=f'''<style>
# 3339:         .settings-form{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:26px;max-width:900px;box-shadow:0 1px 3px rgba(0,0,0,.04)}}
# 3340:         .settings-form h3{{margin:0 0 22px;color:#1e293b;font-size:20px}}
# 3341:         .setting-field{{margin-bottom:18px}}
# 3342:         .setting-field>label{{display:block;font-size:13px;font-weight:600;margin-bottom:7px;color:#334155}}
# 3343:         .setting-field input:not([type=checkbox]),.setting-field textarea{{width:100%;padding:11px 12px;border:1px solid #cbd5e1;border-radius:7px;background:#fff}}
# 3344:         .settings-extra{{margin-top:18px;font-size:13px}}
# 3345:         @media(max-width:800px){{.settings-form{{padding:18px}}}}
# 3346:         </style>
# 3347:         <div class="settings-form">
# 3348:             <h3>{esc(section[1])}</h3>
# 3349:             <form method="POST" action="/save_settings?section={section[0]}">{fields}<button type="submit">Save Changes</button></form>
# 3350:             <div class="settings-extra">{extra}</div>
# 3351:         </div>
# 3352: 

# We want to remove lines 3344 and 3350 (the .settings-extra div and its content)
# And adjust the closing

# Let me just do a line-by-line replacement
output = []
skip_until = -1

for i, line in enumerate(lines):
    if i == 3343:  # After .setting-field input line, skip .settings-extra
        # Skip the .settings-extra line (3344, 0-indexed 3343)
        # But we need to also skip line 3350
        pass
    output.append(line)

# Let me just rewrite the whole file with the changes
print(f"Total lines: {len(lines)}")
print(f"Lines 3337-3352 (0-indexed 3336-3351):")
for i in range(3336, 3352):
    if i < len(lines):
        print(f"  {i+1}: {repr(lines[i])}")
