with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()
for i in range(2498, 2530):
    if i < len(lines):
        print(f'{i+1}: {lines[i][:80]}')