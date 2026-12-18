#!/usr/bin/env python
import sys
import re

# Read app.py and extract THEME_CSS
with open('app.py', 'r') as f:
    content = f.read()

# Find THEME_CSS assignment
match = re.search(r'THEME_CSS\s*=\s*"(.*)"', content, re.DOTALL)
if match:
    theme_css = match.group(1)
else:
    match = re.search(r'THEME_CSS\s*=\s*\((.+?)\)', content, re.DOTALL)
    if match:
        theme_css = match.group(1)
    else:
        print("Could not find THEME_CSS assignment")
        sys.exit(1)

print(f"Found THEME_CSS string ({len(theme_css)} chars)\n")

# Check all required tokens
required = [
    '--bg-surface:', '--primary:', '--warning:', '--pink:', '--cyan:',
    '--green:', '--amber:', '--purple:', '--heading:', '--onaccent:',
    '--input:', '--chart-1:', '--chart-5:'
]
theme_tokens = [
    '--t-bg:', '--t-surface:', '--t-text:', '--t-accent:'
]

print("Required public tokens:")
all_ok = True
for token in required:
    count = theme_css.count(token)
    status = 'OK' if count > 0 else 'MISSING'
    if count == 0:
        all_ok = False
    print(f"  {status}: {token} ({count} times)")

print()
print("Theme-specific tokens:")
for token in theme_tokens:
    count = theme_css.count(token)
    status = 'OK' if count > 0 else 'MISSING'
    if count == 0:
        all_ok = False
    print(f"  {status}: {token} ({count} times)")

print()
if all_ok:
    print("✓ ALL REQUIRED TOKENS PRESENT IN THEME_CSS")
else:
    print("✗ SOME TOKENS ARE MISSING")
