with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    c = f.read()

t1 = "'requisitions': ('', '', '', 'Requisition', None)" in c
t2 = "'employees': ('', 'All Members List', '', 'Members', None)" in c

print('Check 1 - requisitions tuple has None:', t1)
print('Check 2 - employees tuple has None:', t2)