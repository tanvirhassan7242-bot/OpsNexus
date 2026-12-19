#!/usr/bin/env python3
with open('E:\\My Data Base My Work\\OPS Nexus-project\\app.py', 'r') as f:
    content = f.read()

# Find the first content_area = '''
pos = content.find("content_area = '''")
print(f"First content_area = ''' at char position: {pos}")

# Find the next ''' after that - this is the CLOSING quote for this block
end = content.find("'''", pos + 3)
print(f"Next ''' (closing) at char position: {end}")

# Show the context around the closing quote
before = content[pos:pos+50]
print(f"\nOpening context: {repr(before)}")
after = content[end:end+100]
print(f"Closing context: {repr(after)}")

# Count ''' from pos to end
section = content[pos:end+3]
triple_count = section.count("'''")
print(f"\n''' count in section: {triple_count}")
print(f"Should be 2 (opening + closing): {triple_count == 2}")

# Now check what follows the closing '''
rest = content[end+3:]
# Find the next content_area = '''
next_pos = rest.find("content_area = '''")
print(f"\nNext content_area = ''' in rest at: {next_pos}")
if next_pos > 0:
    next_context = rest[next_pos:next_pos+50]
    print(f"Next context: {repr(next_context)}")