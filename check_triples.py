#!/usr/bin/env python3
with open('E:\\My Data Base My Work\\OPS Nexus-project\\app.py', 'r') as f:
    content = f.read()

# Count all ''' sequences
import re
count = content.count("'''")
print(f"Total ''' count: {count}")
print(f"Should be even (pairs): {count % 2 == 0}")

# Find the position of the first content_area = '''
pos = content.find("content_area = '''")
print(f"\nFirst content_area = ''' at char position: {pos}")

# Find the next ''' after that
end = content.find("'''", pos + 3)
print(f"Next ''' after that at char position: {end}")

# Count triple quotes from pos to end
section = content[pos:end+3]
triple_count = section.count("'''")
print(f"''' count in section from content_area to next ''': {triple_count}")
print(f"  (should be 2 - one opening, one closing)")