with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    data = f.read()

old_obsidian = "    'obsidian': _t('Obsidian Black',  'Pure black with cyan accent',    True,  '#050505', '#0d0d0f', '#151518', '#26262b', '#3a3a41', '#f5f5f7', '#d1d1d6', '#8e8e96', '#06b6d4', '#0891b2', '#0c2f38', '#000000', onaccent='#04181c')"

new_obsidian = "    'obsidian': _t('Obsidian',       'Dark obsidian + champagne gold', True,  '#0f172a', '#1e293b', '#1e293b', '#F59E0B', '#F59E0B', '#E5C158', '#E5C158', '#94a3b8', '#64748b', '#1e293b', '#E5C158')"

if old_obsidian in data:
    data = data.replace(old_obsidian, new_obsidian)
    with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
        f.write(data)
    print('SUCCESS: Replaced obsidian theme with champagne gold accents')
else:
    print('old_obsidian not found')
    idx = data.find("'obsidian'")
    if idx >= 0:
        print('Found at index', idx)
        print(repr(data[idx:idx+300]))