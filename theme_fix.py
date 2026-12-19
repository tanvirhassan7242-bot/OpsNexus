#!/usr/bin/env python3
import sys

PATH = r"E:\My Data Base My Work\OPS Nexus-project\app.py"
with open(PATH, "r", encoding="utf-8") as f:
    content = f.read()

# Replace the theme vars format string
old = '''html[data-theme="%s"]{--bg:%s;--bg-surface:%s;--bg-surface2:%s;--border:%s;--border-in:%s;--text:%s;--text2:%s;--text-muted:%s;--accent:%s;--accent-hover:%s;--accent-soft:%s;--heading:%s;--on-accent:%s;--input:%s;--chart-1:%s;--chart-2:%s;--chart-3:%s;--chart-4:%s;--chart-5:%s}'''

new = '''html[data-theme="%s"]{--bg:%s;--bg-surface:%s;--bg-surface2:%s;--border:%s;--border-in:%s;--text:%s;--text2:%s;--text-muted:%s;--accent:%s;--accent-hover:%s;--accent-soft:%s;--primary:%s;--warning:%s;--pink:%s;--cyan:%s;--green:%s;--amber:%s;--purple:%s;--heading:%s;--on-accent:%s;--input:%s;--chart-1:%s;--chart-2:%s;--chart-3:%s;--chart-4:%s;--chart-5:%s}'''

if old in content:
    content = content.replace(old, new)
    print("Theme vars format string replaced")
else:
    print("ERROR: Could not find old format string")
    sys.exit(1)

with open(PATH, "w", encoding="utf-8") as f:
    f.write(content)

print("Done!")