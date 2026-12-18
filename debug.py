with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', 'r') as f:
    content = f.read()

# Find the two problematic lines
idx = content.find("confirmButtonColor:'#2563EB'}")
print('Found confirmButtonColor:#2563EB single brace at index:', idx)
if idx >= 0:
    print('Context:', repr(content[idx-10:idx+50]))

idx2 = content.find("confirmButtonColor:'#dc2626'}")
print('Found confirmButtonColor:#dc2626 single brace at index:', idx2)
if idx2 >= 0:
    print('Context:', repr(content[idx2-10:idx2+50]))