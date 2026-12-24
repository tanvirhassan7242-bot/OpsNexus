with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'rb') as f:
    data = f.read()
lines = data.split(b'\n')

# Show lines 2490-2505 with exact bytes
for i in range(2490, 2510):
    # Show line number and content
    print(f'{i+1:6d}: {lines[i]}') 