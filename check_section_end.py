#!/usr/bin/env python3
with open('E:\\My Data Base My Work\\OPS Nexus-project\\app.py', 'r') as f:
    content = f.read()

# Find the first content_area = '''
pos = content.find("content_area = '''")
print(f"content_area = ''' at char position: {pos}")

# Find the next ''' after that
end = content.find("'''", pos + 3)
print(f"Next ''' after that at char position: {end}")

# Show what's between them
between = content[pos:end+3]
print(f"\nLength between: {len(between)} chars")
print(f"\nLast 200 chars of section:")
print(repr(between[-200:]))