#!/usr/bin/env python3
with open('app.py', 'r') as f:
    content = f.read()

# The exact string to search for (note the {{ is literal in the file, escaped differently)
search = """content_area=f'''<style>
        .settings-form{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:26px;max-width:900px;box-shadow:0 1px 3px rgba(0,0,0,.04)}}
        .settings-form h3{{margin:0 0 22px;color:#1e293b;font-size:20px}}
        .setting-field{{margin-bottom:18px}}
        .setting-field>label{{display:block;font-size:13px;font-weight:600;margin-bottom:7px;color:#334155}}
        .setting-field input:not([type=checkbox]),.setting-field textarea{{width:100%;padding:11px 12px;border:1px solid #cbd5e1;border-radius:7px;background:#fff}}
        @media(max-width:800px){{.settings-form{{padding:18px}}}}
        </style>
        <div class="settings-form">
            <h3>{esc(section[1])}</h3>
            <form method="POST" action="/save_settings?section={section[0]}">{fields}<button type="submit">Save Changes</button></form>
            <div class="settings-extra">{extra}</div>
        </div>"""

replace = """content_area=f'''<style>
        .settings-form{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:26px;max-width:900px;box-shadow:0 1px 3px rgba(0,0,0,.04)}}
        .settings-form h3{{margin:0 0 22px;color:#1e293b;font-size:20px}}
        .setting-field{{margin-bottom:18px}}
        .setting-field>label{{display:block;font-size:13px;font-weight:600;margin-bottom:7px;color:#334155}}
        .setting-field input:not([type=checkbox]),.setting-field textarea{{width:100%;padding:11px 12px;border:1px solid #cbd5e1;border-radius:7px;background:#fff}}
        @media(max-width:800px){{.settings-form{{padding:18px}}}}
        </style>
        <div class="settings-form">
            <h3>{esc(section[1])}</h3>
            <form method="POST" action="/save_settings?section={section[0]}">{fields}<button type="submit">Save Changes</button></form>
        </div>"""

if search in content:
    content = content.replace(search, replace)
    with open('app.py', 'w') as f:
        f.write(content)
    print('✓ Successfully removed settings-extra div')
else:
    print('✗ Search string not found')
    # Debug: find where settings-extra appears
    idx = content.find('settings-extra')
    if idx >= 0:
        print(f'Found at index {idx}')
        print(repr(content[idx:idx+200]))
    else:
        print('  NOT found in content')
