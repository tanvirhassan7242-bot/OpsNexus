#!/usr/bin/env python
import sys
sys.path.insert(0, r'E:\My Data Base My Work\OPS Nexus-project')

from app import app

# List all registered routes
print("Registered routes:")
for rule in app.url_map.iter_rules():
    print(f"  {rule.rule} -> {rule.endpoint}")