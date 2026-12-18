f=open(r"E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py"); lines=f.readlines(); f.close()
idx=next(i for i,l in enumerate(lines) if "elif tab == 'employees':" in l)
print(f"employees tab starts at line {idx+1}")
print("".join(lines[idx:idx+50]))