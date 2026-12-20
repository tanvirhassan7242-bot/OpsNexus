with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py.bak', 'r') as f:
    content = f.read()
print(f'app.py.bak length: {len(content)} chars')

# Check for the anchor - the overview closing ''' before elif tab == 'requisitions'
anchor = "        " + "'" * 3 + "\n    elif tab == 'requisitions':"
idx = content.find(anchor)
print(f'Anchor found at: {idx}')
if idx >= 0:
    print(f'Context: {repr(content[idx:idx+100])}')