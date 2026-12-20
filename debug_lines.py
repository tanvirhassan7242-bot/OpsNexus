with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    lines = f.readlines()
for i in range(2230, 2260):
    if i < len(lines):
        print(f'{i+1}: {lines[i][:100]}')