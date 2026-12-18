#!/usr/bin/env python3
with open('app.py', 'rb') as f:
    content = f.read()

# Just find where settings-extra appears
idx = content.find(b'settings-extra')
print(f"'settings-extra' found at byte index: {idx}")

if idx >= 0:
    # Print context
    start = max(0, idx - 50)
    end = min(len(content), idx + 200)
    print("Context around settings-extra:")
    print(repr(content[start:end]))
    
# Also find content_area
idx2 = content.find(b'content_area=f')
print(f"\n'content_area=f' found at byte index: {idx2}")
if idx2 >= 0:
    start = max(0, idx2 - 50)
    end = min(len(content), idx2 + 200)
    print("Context around content_area=f:")
    print(repr(content[start:end]))
