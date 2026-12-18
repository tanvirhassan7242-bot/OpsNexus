import sys
import re

# Read app.py and extract THEME_CSS
with open('app.py', 'r') as f:
    content = f.read()

# Find THEME_CSS assignment and run the function
# Extract code before THEME_CSS = _build_theme_css()
exec_part = content.split('THEME_CSS = _build_theme_css()')[0]

# Execute just the imports and function definitions we need
# We need to manually call _build_theme_css
# Let's find and extract the function source, then call it

# Actually, let's just check the THEME_CSS string directly from the file
# by looking at the pattern

# Find THEME_CSS = ... pattern
match = re.search(r'THEME_CSS\s*=\s*"(.*)"', content, re.DOTALL)
if match:
    theme_css = match.group(1)
    print(f"Found THEME_CSS string ({len(theme_css)} chars)")
else:
    # Try extracting from the function call
    match = re.search(r'THEME_CSS\s*=\s*_build_theme_css\(\)', content)
    if match:
        # We need to actually call the function
        # Let's create a minimal test
        print("Found _build_theme_css() call, need to execute it")
    else:
        print("Could not find THEME_CSS assignment")
        sys.exit(1)

# Check all required tokens
required = [
    '--bg-surface:', '--primary:', '--warning:', '--pink:', '--cyan:',
    '--green:', '--amber:', '--purple:', '--heading:', '--onaccent:',
    '--input:', '--chart-1:', '--chart-5:'
]
theme_tokens = ['--t-bg:', '--t-surface:', '--t-text:', '--t-accent:']

print()
print("Required public tokens:")
all_ok = True
for token in required:
    count = theme_css.count(token)
    status = "OK" if count > 0 else "MISSING"
    if count == 0:
        all_ok = False
    print(f"  {status}: {token} ({count} times)")

print()
print("Theme-specific tokens:")
for token in theme_tokens:
    count = theme_css.count(token)
    status = "OK" if count > 0 else "MISSING"
    if count == 0:
        all_ok = False
    print(f"  {status}: {token} ({count} times)")

print()
if all_ok:
    print("ALL REQUIRED TOKENS PRESENT")
else:
    print("SOME TOKENS ARE MISSING")