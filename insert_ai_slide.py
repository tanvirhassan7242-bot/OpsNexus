#!/usr/bin/env python
import sys

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    lines = f.readlines()

# Insert the ai_slide elif block after line 2037 (employees elif)
# Line 2037 is at index 2036 (0-based)
# We want to insert after line 2037 (index 2037), pushing the rest down

ai_slide_elif = """        elif tab == 'ai_slide':
            slide_data = ''
            try:
                import json, os
                from datetime import datetime
                slide_db = os.path.join(tempfile.gettempdir(), "opsnexus_slide_db.json")
                if os.path.exists(slide_db):
                    with open(slide_db, 'r') as sf:
                        slides = json.load(sf)
                    for s in slides[-10:]:
                        slide_data += f'''
                      <div style="background: var(--surface); border-radius: 8px; padding: 16px; margin: 16px 0; border-left: 4px solid var(--accent);">
                        <div style="font-weight: 600; color: var(--text); font-size: 14px; margin-bottom: 8px;">{esc(s.get('title', 'Slide'))}</div>
                        <div style="font-size: 12px; color: var(--muted); margin-bottom: 8px;">{esc(s.get('created', 'No date'))}</div>
                        <div style="font-size: 13px; color: var(--muted); line-height: 1.5;">{esc(s.get('content', ''))}</div>
                      </div>'''
                else:
                    slide_data = '<div style="color: var(--muted); padding: 40px; text-align: center;">No slide data found.</div>'
            except Exception:
                slide_data = '<div style="color: var(--muted); padding: 40px; text-align: center;">Error loading slides.</div>'
            content_area = f'''<div style="padding: 24px; background: var(--background); color: var(--text); min-height: 400px;">
              <h2 style="margin-top: 0; color: var(--text); font-size: 24px;">AI Slide Library</h2>
              <div style="background: var(--surface); border-radius: 8px; padding: 16px; margin: 24px 0; border-left: 4px solid var(--accent);">
                <div style="font-size: 14px; color: var(--muted);">Recent Slides</div>
                {slide_data}
              </div>
            </div>'''
"""

# Insert at index 2037 (after line 2037, which is the employees elif at index 2036)
new_lines = lines[:2037] + [ai_slide_elif] + lines[2037:]

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w') as f:
    f.writelines(new_lines)

print(f'✓ Inserted AI Slide elif block. Total lines: {len(new_lines)}')