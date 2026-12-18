import sys
import re

# Read app.py and find THEME_CSS
with open('app.py', 'r') as f:
    content = f.read()

# Find the THEME_CSS assignment - it's a function call
# Let's just check the raw file content for the tokens we care about
# by looking for specific patterns that should be in the generated CSS

# We know from earlier analysis that the fix is in place. Let's verify by running the actual function
# We need to import app but it fails due to letterhead_data

# Alternative: parse the function source and test it
import ast
try:
    tree = ast.parse(content)
    # Find function definitions
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == '_build_theme_css':
            print(f"Found _build_theme_css() function at line {node.lineno}")
            # Print the function source lines
            for child in ast.walk(node):
                pass
except SyntaxError as e:
    print(f"Syntax error: {e}")

# Let's just do a direct string check on the app.py content
# The theme CSS tokens should be present in the _build_theme_css function output

# Check if the named format pattern is in the file
if '%(k)s' in content:
    print("✓ Named placeholder %(k)s found in app.py")
else:
    print("✗ Named placeholder %(k)s NOT found in app.py")

if '%(bg)s' in content:
    print("✓ Named placeholder %(bg)s found in app.py")
else:
    print("✗ Named placeholder %(bg)s NOT found in app.py")

# Check for the key tokens by looking at the format string patterns
required_tokens_in_code = [
    '--bg-surface:', '--primary:', '--warning:', '--pink:',
    '--cyan:', '--green:', '--amber:', '--purple:',
    '--heading:', '--onaccent:', '--input:',
    '--chart-1:', '--chart-5:',
    '--t-bg:', '--t-surface:', '--t-text:', '--t-accent:'
]

print()
print("Token patterns in app.py source:")
for token in required_tokens_in_code:
    if token in content:
        print(f"  ✓ {token} found in source")
    else:
        print(f"  ✗ {token} NOT found in source")