#!/usr/bin/env python
import os
os.chdir(r'E:\My Data Base My Work\OPS Nexus-project')
with open('app.py', 'r') as f:
    c = f.read()

t1 = "'requisitions': ('', '', '', 'Requisition', None)" in c
t2 = 'icon_html' in c and 'title_html' in c
t3 = 'toolbar_html' in c
t4 = '🔍 Filter' in c
t4b = '+ Add New Requisition' in c
t5 = 'req_filter_button_html' not in c
t6 = 'master_req_chk' not in c

print('Check 1 - requisitions tuple has None:', t1)
print('Check 2 - d3_hero has conditional icon/title:', t2)
print('Check 3 - toolbar_html in content:', t3)
print('Check 4 - Filter button:', t4)
print('Check 4b - + Add New Requisition:', t4b)
print('Check 5 - req_filter_button_html removed:', t5)
print('Check 6 - master_req_chk removed:', t6)

all_ok = t1 and t2 and t3 and t4 and t4b and t5 and t6
print()
print('ALL CHECKS PASSED' if all_ok else 'SOME CHECKS FAILED')