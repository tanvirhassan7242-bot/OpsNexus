#!/usr/bin/env python
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    lines = f.readlines()

# The structure we need:
# After line 2127 (which is "        '''" at 8 spaces, closing content_area),
# then line 2128 is "    elif tab == 'requisitions':" at 4 spaces

# We need to insert between 2127 and 2128:
# 1. elif tab == 'employees': block with content_area = ''' employees HTML
# 2. elif tab == 'ai_slide': block with content_area = ''' ai_slide HTML

# Insert at index 2127 (after line 2127 at index 2126, before line 2128 at index 2127)

employees_block = """    elif tab == 'employees':
            emp_rows = '''''
                <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 18px;">
                  <h2 style="margin: 0; color: var(--text); font-size: 20px;">All Members List</h2>
                  <p style="margin: 3px 0 0 0; color: var(--text-muted); font-size: 13px;">List of all system users</p>
                </div>
                <div style="display: flex; gap: 8px; align-items: center;">
                  <button class="btn-refresh" style="padding: 6px 12px; background: var(--accent); color: var(--on-accent); border: none; border-radius: 6px; font-size: 12px; cursor: pointer;" title="Manual refresh">Refresh</button>
                  <span class="live-indicator" style="color: var(--warning); font-size: 12px;">Live</span>
                </div>
                <div style="overflow-x: auto; border: 1px solid var(--border); border-radius: 8px; padding: 16px;">
                  <table style="width: 100%; border-collapse: collapse; font-size: 13px;">
                    <thead>
                      <tr style="border-bottom: 2px solid var(--border); padding-bottom: 8px;">
                        <th style="width: 30%;">Name</th>
                        <th style="width: 25%;">Designation</th>
                        <th style="width: 20%;">Phone</th>
                        <th style="width: 15%;">Operator</th>
                        <th style="width: 10%;">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr><td colspan="5" style="text-align: center; color: #64748b;">No employees found.</td></tr>
                    </tbody>
                  </table>
                </div>
              </div>'''  # employees content_area assignment
    elif tab == 'ai_slide':
            slide_data = '''''
                <div style="background: var(--surface); border-radius: 8px; padding: 16px; margin: 16px 0; border-left: 4px solid var(--accent);">
                  <div style="font-weight: 600; color: var(--text); font-size: 14px; margin-bottom: 8px;">{esc(s.get('title', 'Slide'))}</div>
                  <div style="font-size: 12px; color: var(--muted); margin-bottom: 8px;">{esc(s.get('created', 'No date'))}</div>
                  <div style="font-size: 13px; color: var(--muted); line-height: 1.5;">{esc(s.get('content', ''))}</div>
                </div>'''''
            content_area = '''''
                <div style="padding: 24px; background: var(--background); color: var(--text); min-height: 400px;">
                  <h2 style="margin-top: 0; color: var(--text); font-size: 24px;">AI Slide Library</h2>
                  <div style="background: var(--surface); border-radius: 8px; padding: 16px; margin: 24px 0; border-left: 4px solid var(--accent);">
                    <div style="font-size: 14px; color: var(--muted);">Recent Slides</div>
                    {slide_data}
                  </div>
                </div>'''  # ai_slide content_area assignment
"""

# Insert after line 2127 (index 2126), before line 2128 (index 2127)
# Line 2127 in 1-based is at index 2126 in 0-based
insert_idx = 2127  # after the 2127th line (0-based index 2126), so insert at 2127

new_lines = lines[:insert_idx] + [employees_block] + lines[insert_idx:]

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w') as f:
    f.writelines(new_lines)

print(f'✓ Inserted employees and AI Slide blocks. Total lines: {len(new_lines)}')