with open(r"E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py") as f:
    content = f.read()
idx = content.find("elif tab == 'employees':")
print(content[idx:idx+3000])