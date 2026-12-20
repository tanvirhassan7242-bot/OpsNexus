#!/usr/bin/env python
"""Fix AI Slide blank screen by adding tab content branch."""

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    content = f.read()

old = """            content_area = '''

      <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 18px;">
        <div>
          <h2 style="margin: 0; color: var(--text); font-size: 20px;">Dashboard</h2>
          <p style="margin: 3px 0 0 0; color: var(--text-muted); font-size: 13px;">Live business overview</p>
        </div>
        <div style="display: flex; gap: 8px; align-items: center;">
          <button class="btn-refresh" style="padding: 6px 12px; background: var(--accent); color: var(--on-accent); border: none; border-radius: 6px; font-size: 12px; cursor: pointer;" title="Manual refresh">Refresh</button>
          <span class="live-indicator" style="color: var(--warning); font-size: 12px;">Live</span>
        </div>"""

new = """            content_area = '''

      <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 18px;">
        <div>
          <h2 style="margin: 0; color: var(--text); font-size: 20px;">Dashboard</h2>
          <p style="margin: 3px 0 0 0; color: var(--text-muted); font-size: 13px;">Live business overview</p>
        </div>
        <div style="display: flex; gap: 8px; align-items: center;">
          <button class="btn-refresh" style="padding: 6px 12px; background: var(--accent); color: var(--on-accent); border: none; border-radius: 6px; font-size: 12px; cursor: pointer;" title="Manual refresh">Refresh</button>
          <span class="live-indicator" style="color: var(--warning); font-size: 12px;">Live</span>
        </div>
    elif tab == 'ai_slide':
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

if old in content:
    content = content.replace(old, new)
    print('✓ Replacement successful - AI Slide content added')
else:
    print('✗ Pattern not found')
    # Debug
    idx = content.find('            content_area = '''')
    if idx >= 0:
        print(f'Found at index {idx}')
        print(repr(content[idx:idx+300]))

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w') as f:
    f.write(content)

print('✓ File written')