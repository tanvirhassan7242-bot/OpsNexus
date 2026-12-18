with open(r"E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py") as f:
    lines = f.readlines()

for i in range(2792, 2810):
    if i < len(lines):
        line = lines[i].rstrip()
        open_b = line.count('{')
        close_b = line.count('}')
        print(f"{i+1}: open={open_b} close={close_b} | {line[:80]}")