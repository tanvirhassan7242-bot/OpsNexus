with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    lines = f.readlines()
for i in range(len(lines)):
    if "req_filter_button_html" in lines[i]:
        print(f"Line {i+1}: {lines[i][:80]}")
        break
for i in range(len(lines)):
    if "master_req_chk" in lines[i]:
        print(f"Line {i+1}: {lines[i][:80]}")
        break