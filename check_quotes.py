#!/usr/bin/env python3
with open('E:\\My Data Base My Work\\OPS Nexus-project\\app.py', 'r') as f:
    content = f.read()

# Find all content_area = ''' positions
import re
positions = [m.start() for m in re.finditer(r"content_area = '''", content)]
print(f"content_area = ''' positions: {positions}")

# For each, find the next ''' after it
for pos in positions:
    end = content.find("'''", pos + 3)
    print(f"  First ''' at {pos}, next ''' at {end}")
    if end > 0:
        # Check what's around the closing quote
        snippet = content[max(0, end-20):end+50]
        print(f"  Around closing: {repr(snippet)}")
    print()