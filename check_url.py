#!/usr/bin/env python
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    content = f.read()

# Count occurrences of url_url_for vs url_for
count_url_url_for = content.count('url_url_for')
count_url_for = content.count('url_for')

print(f"url_url_for: {count_url_url_for}")
print(f"url_for: {count_url_for}")

# Show where url_url_for is used
idx = content.find('url_url_for')
if idx >= 0:
    start = max(0, idx - 50)
    end = min(len(content), idx + 50)
    print(f"Context: ...{content[start:end]}...")