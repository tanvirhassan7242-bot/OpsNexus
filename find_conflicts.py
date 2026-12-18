import re
for path in [r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\workflow_state.md']:
    with open(path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    print('==', path, '==')
    for i, l in enumerate(lines):
        if l.startswith('<<<<<<<') or l.startswith('=======') or l.startswith('>>>>>>>'):
            print(f'  line {i+1}: {l.rstrip()}')
