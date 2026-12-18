import sys
import re

with open('app.py', 'r') as f:
    content = f.read()

# Find all dropdown-content HTML blocks
# Looking for the pattern in the requisitions and users tables
pattern = r'<div class="dropdown-content"[^>]*>.*?</div>'
matches = re.findall(pattern, content, re.DOTALL)
for i, m in enumerate(matches[:8]):
    print(f'=== Match {i+1} ===')
    print(m[:400])
    print()