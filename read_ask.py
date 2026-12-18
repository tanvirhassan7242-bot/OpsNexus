with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    lines = f.readlines()
output = ''
for i in range(1047, 1080):
    if i < len(lines):
        output += f'{i+1}: {lines[i][:200]}\n'
print(output)