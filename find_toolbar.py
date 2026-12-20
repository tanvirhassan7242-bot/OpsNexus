with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    content = f.read()
idx = content.find("toolbar_label = _D3_HERO[tab]")
print('Found at:', idx)
if idx >= 0:
    print(content[idx:idx+800])