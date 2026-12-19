import re
with open('app.py') as f:
    content = f.read()
match = re.search(r'THEME_CSS\s*=\s*"(.*)"', content, re.DOTALL)
if match:
    theme_css = match.group(1)
    print(f'Found THEME_CSS string ({len(theme_css)} chars)')
else:
    match = re.search(r'THEME_CSS\s*=\s*\((.+?)\)', content, re.DOTALL)
    if match:
        theme_css = match.group(1)
        print(f'Found THEME_CSS tuple ({len(theme_css)} chars)')
    else:
        print('Could not find THEME_CSS assignment')

# Check required tokens
required = [
    '--bg-surface:', '--primary:', '--warning:', '--pink:', '--cyan:',
    '--green:', '--amber:', '--purple:', '--heading:', '--onaccent:',
    '--input:', '--chart-1:', '--chart-5:'
]
theme_tokens = [
    '--t-bg:', '--t-surface:', '--t-text:', '--t-accent:'
]

print('Required public tokens:')
all_ok = True
for token in required:
    count = theme_css.count(token)
    status = 'OK' if count > 0 else 'MISSING'
    if count == 0:
        all_ok = False
    print(f'  {status}: {token} ({count} times)')

print()
print('Theme-specific tokens:')
for token in theme_tokens:
    count = theme_css.count(token)
    status = 'OK' if count > 0 else 'MISSING'
    if count == 0:
        all_ok = False
    print(f'  {status}: {token} ({count} times)')

print()
if all_ok:
    print('ALL REQUIRED TOKENS PRESENT IN THEME_CSS')
else:
    print('SOME TOKENS ARE MISSING')