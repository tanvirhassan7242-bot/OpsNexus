with open('app.py') as f:
    lines = f.readlines()
# Search lines 2685-2710 for req['id'] usage
for i in range(2684, 2715):
    line = lines[i]
    if "req['id']" in line:
        print(f'{i+1}: {line.rstrip()}')