with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Line 2824 (0-indexed: 2823) - the sections line
# Line 2836-2847 (0-indexed: 2835-2846) - the content_area block

# Find the exact line with sections=
sections_line_idx = None
content_area_start = None
content_area_end = None

for i, line in enumerate(lines):
    if 'sections=[' in line and 'General / Company' in line:
        sections_line_idx = i
    if 'content_area=f' in line and '.settings-form' in line:
        content_area_start = i

print(f"sections_line_idx: {sections_line_idx}")
print(f"content_area_start: {content_area_start}")

# Replace sections line
new_sections = "        sections=[\n            ('general','1. General / Company',[('company_name','Company name','text'),('currency_symbol','Currency symbol','text'),('date_format','Date format','text'),('rows_per_page','Default rows per page','number')]),\n            ('operator','2. Operator & Recharge',[('active_operators','Active operators','json'),('default_balance','Default balance','number'),('min_balance','Minimum balance','number'),('max_balance','Maximum balance','number'),('low_balance_limit','Low balance alert','number')]),\n            ('security','3. Security & Access',[('reject_remark_required','Require remark on rejection','bool'),('admin_can_add','Admin can add members','bool'),('admin_can_delete','Admin can delete members','bool'),('admin_can_approve','Admin can approve users','bool'),('hr_can_add','HR can add members','bool'),('hr_can_delete','HR can delete members','bool'),('hr_can_approve','HR can approve users','bool')]),\n            ('theme','4. Page & Theme Setup',[('theme','Apply theme','select','default','obsidian','ocean','emerald','violet','sunset','rose','midnight','charcoal','forest','aurora','indigo','teal','sand','slate','opsnexus','opsdark','sky')]),\n            ('activity','5. Activity Logs',[('clear-logs','Clear activity logs','post')])\n        ]\n"

lines[sections_line_idx] = new_sections

# Now replace the f-string content_area block (lines 2836-2847)
# Find the lines from content_area_start to the closing '''
content_lines = []
for i in range(content_area_start, min(content_area_start + 15, len(lines))):
    content_lines.append(lines[i])
    if "'''" in lines[i]:
        content_area_end = i
        break

print(f"content_area_end: {content_area_end}")
print("Content lines:")
for j, cl in enumerate(content_lines):
    print(f"  {content_area_start + j}: {cl[:100]}")

# Replace those lines with the new styled content_area
new_content = ['        content_area=\'<style>.settings-form{background:#0f172a;border:1px solid #334463;border-radius:10px;padding:26px;max-width:900px;box-shadow:0 1px 3px rgba(0,0,0,.5);color:#E5C158}.settings-form h3{margin:0 0 22px;color:#E5C158;font-size:20px}.setting-field{margin-bottom:18px}.setting-field>label{display:block;font-size:13px;font-weight:600;margin-bottom:7px;color:#94a3b8}.setting-field input:not([type=checkbox]),.setting-field textarea{width:100%;padding:11px 12px;border:1px solid #334463;border-radius:7px;background:#1e293b;color:#E5C158}.setting-field input[type=checkbox]{accent-color: #F59E0B}@media(max-width:800px){.settings-form{padding:18px}}</style><div class="settings-form"><h3>%s</h3><form method="POST" action="/save_settings?section=%s">%s<button type="submit">Save Changes</button></form></div>\' % (esc(section[1]), section[0], fields))\n']

# Replace lines from content_area_start to content_area_end
lines = lines[:content_area_start] + new_content + lines[content_area_end + 1:]

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print('SUCCESS: Redesigned Settings page with organized sections and obsidian/gold styling')