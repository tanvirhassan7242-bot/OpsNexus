#!/usr/bin/env python
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    lines = f.readlines()

# Insert elif tab == 'employees': after line 2030 (if not bv_labels:)
# Line 2030 is at index 2030, we insert after it (at index 2031)
# The employees elif should be at 8 spaces (same level as elif tab == 'overview')
# Its body will be at 12 spaces

employees_elif = "    elif tab == 'employees':\n        emp_rows = '''\n              <div style=\"display: flex; align-items: center; justify-content: space-between; margin-bottom: 18px;\">\n                <div>\n                  <h2 style=\"margin: 0; color: var(--text); font-size: 20px;\">All Members List</h2>\n                  <p style=\"margin: 3px 0 0 0; color: var(--text-muted); font-size: 13px;\">List of all system users</p>\n                </div>\n                <div style=\"display: flex; gap: 8px; align-items: center;\">\n                  <button class=\"btn-refresh\" style=\"padding: 6px 12px; background: var(--accent); color: var(--on-accent); border: none; border-radius: 6px; font-size: 12px; cursor: pointer;\" title=\"Manual refresh\">Refresh</button>\n                  <span class=\"live-indicator\" style=\"color: var(--warning); font-size: 12px;\">Live</span>\n                </div>\n              </div>\n              <div style=\"overflow-x: auto; border: 1px solid var(--border); border-radius: 8px; padding: 16px;\">\n                <table style=\"width: 100%; border-collapse: collapse; font-size: 13px;\">\n                  <thead>\n                    <tr style=\"border-bottom: 2px solid var(--border); padding-bottom: 8px;\">\n                      <th style=\"width: 30%;\">Name</th>\n                      <th style=\"width: 25%;\">Designation</th>\n                      <th style=\"width: 20%;\">Phone</th>\n                      <th style=\"width: 15%;\">Operator</th>\n                      <th style=\"width: 10%;\">Status</th>\n                    </tr>\n                  </thead>\n                  <tbody>\"\" + emp_rows + \"\"</tbody>\n                </table>\n              </div>\n            \"\""

# Insert at index 2031 (after line 2030, which is the if not bv_labels: line)
new_lines = lines[:2031] + [employees_elif] + lines[2031:]

# Now insert elif tab == 'ai_slide': before the requisitions elif
# Find line with '    elif tab == requisitions'
ai_slide_elif = "    elif tab == 'ai_slide':\n        slide_data = ''\n        try:\n            import json, os\n            from datetime import datetime\n            slide_db = os.path.join(tempfile.gettempdir(), \"opsnexus_slide_db.json\")\n            if os.path.exists(slide_db):\n                with open(slide_db, 'r') as sf:\n                    slides = json.load(sf)\n                for s in slides[-10:]:\n                    slide_data += f\"\"\"                      <div style=\"background: var(--surface); border-radius: 8px; padding: 16px; margin: 16px 0; border-left: 4px solid var(--accent);\">\n                        <div style=\"font-weight: 600; color: var(--text); font-size: 14px; margin-bottom: 8px;\">{esc(s.get('title', 'Slide'))}</div>\n                        <div style=\"font-size: 12px; color: var(--muted); margin-bottom: 8px;\">{esc(s.get('created', 'No date'))}</div>\n                        <div style=\"font-size: 13px; color: var(--muted); line-height: 1.5;\">{esc(s.get('content', ''))}</div>\n                      </div>\"\"\"\n                else:\n                    slide_data = '<div style=\"color: var(--muted); padding: 40px; text-align: center;\">No slide data found.</div>'\n            except Exception:\n                slide_data = '<div style=\"color: var(--muted); padding: 40px; text-align: center;\">Error loading slides.</div>'\n        content_area = f\"\"\"<div style=\"padding: 24px; background: var(--background); color: var(--text); min-height: 400px;\">\n          <h2 style=\"margin-top: 0; color: var(--text); font-size: 24px;\">AI Slide Library</h2>\n          <div style=\"background: var(--surface); border-radius: 8px; padding: 16px; margin: 24px 0; border-left: 4px solid var(--accent);\">\n            <div style=\"font-size: 14px; color: var(--muted);\">Recent Slides</div>\n            {slide_data}\n          </div>\n        </div>\"\"\""

# Find the line number for the requisitions elif
requisitions_line_num = None
for i, line in enumerate(new_lines):
    stripped = line.strip()
    if stripped.startswith("elif tab == 'requisitions'"):
        requisitions_line_num = i
        break

if requisitions_line_num is not None:
    new_lines = new_lines[:requisitions_line_num] + [ai_slide_elif] + new_lines[requisitions_line_num:]
    print(f'✓ Inserted AI Slide elif at line {requisitions_line_num + 1}')
else:
    print('✗ Could not find requisitions line to insert AI Slide')
    # Fallback: append after the last elif
    new_lines.append(ai_slide_elif)
    print('✓ Appended AI Slide elif at end')

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w') as f:
    f.writelines(new_lines)

print(f'✓ Total lines: {len(new_lines)}')
print('✓ Fixed employees and AI Slide tab blocks')