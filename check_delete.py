#!/usr/bin/env python3
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    lines = f.readlines()
for i in range(len(lines)):
    if 'delete_msg =' in lines[i] or 'delete_msg= request' in lines[i]:
        print(f'{i+1}: {lines[i][:150]}')
