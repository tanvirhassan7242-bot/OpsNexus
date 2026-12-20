#!/usr/bin/env python
"""Fix AI Slide blank screen by adding tab content branch."""

import sys

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    content = f.read()

# Find the employees content_area ending and add ai_slide after it
# Look for the pattern after the employees block
idx = content.find(
    '            content_area = '''\\n'
    '      <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 18px;">\\n'
)

if idx >= 0:
    # Insert ai_slide handling after this
    insert_text = """        elif tab == 'ai_slide':
            slide_data = ''
            try:
                import json, os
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

    # Find the exact split point - after the content_area = ''' and the div line
    # The idx points to start of "            content_area = '''"
    # We need to go past that line and the div line
    split_pos = content.find('      <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 18px;">', idx)
    if split_pos >= 0:
        split_pos = content.find('\\n', split_pos) + 1  # move past the newline
        
        before = content[:split_pos]
        after = content[split_pos:]
        new_content = before + insert_text + '\\n' + after
        content = new_content
        print('✓ Inserted AI Slide block')
    else:
        print('✗ Could not find split position')
else:
    print('✗ Pattern not found')

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w') as f:
    f.write(content)

print('✓ File written successfully')