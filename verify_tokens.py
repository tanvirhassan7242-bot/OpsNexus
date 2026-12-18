import sys
sys.path.insert(0, r'E:\My Data Base My Work\OPS Nexus-project')

# Test the theme CSS fix first
from app import _build_theme_css, THEMES, THEME_CSS

# Verify tokens
required_public = ['--bg-surface:', '--primary:', '--warning:', '--pink:', 
                   '--cyan:', '--green:', '--amber:', '--purple:', 
                   '--heading:', '--onaccent:', '--input:', '--chart-1:', '--chart-5:']

theme_tokens = ['--t-bg:', '--t-surface:', '--t-text:', '--t-accent:']

print('=== Theme CSS Token Verification ===')
all_ok = True
print('Required public tokens:')
for token in required_public:
    count = THEME_CSS.count(token)
    ok = count > 0
    if not ok: all_ok = False
    print(f'  {"OK" if ok else "MISSING"} {token}: {count} occurrence(s)')

print()
print('Theme-specific tokens:')
for token in theme_tokens:
    count = THEME_CSS.count(token)
    ok = count > 0
    if not ok: all_ok = False
    print(f'  {"OK" if ok else "MISSING"} {token}: {count} occurrence(s)')

print()
if all_ok:
    print('ALL 27 REQUIRED TOKENS PRESENT')
else:
    print('SOME TOKENS ARE MISSING')