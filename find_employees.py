with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    lines = f.readlines()
# Find where employees list is built/loaded
for i in range(len(lines)):
    if 'employees' in lines[i].lower() and '=' in lines[i] and 'emp' in lines[i].lower():
        # Show context
        start = max(0, i-2)
        end = min(len(lines), i+3)
        for j in range(start, end):
            print(f'{j+1}: {lines[j].rstrip()[:120]}')
        print()
        break