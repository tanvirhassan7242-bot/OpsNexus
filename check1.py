#!/usr/bin/env python3
import sys
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    content = f.read()

# Check 1: requisitions tuple has no 'Submit'
check1 = "'requisitions': ('', '', '', 'Requisition', None)" in content
print('Check 1 - requisitions tuple has None:', check1)

# Check 2: d3_hero has conditional icon/title
check2 = 'icon_html' in content and 'title_html' in content
print('Check 2 - d3_hero has conditional icon/title:', check2)

# Check 3: requisitions toolbar HTML
check3 = 'toolbar_html' in content
print('Check 3 - toolbar_html in content:', check3)

# Check 4: Filter button
check4 = '🔍 Filter' in content
print('Check 4 - Filter button:', check4)

# Check 4b: + Add New Requisition
check4b = '+ Add New Requisition' in content
print('Check 4b - + Add New Requisition:', check4b)

# Check 5: req_filter_button_html removed
check5 = 'req_filter_button_html' not in content
print('Check 5 - req_filter_button_html removed:', check5)

# Check 6: master_req_chk removed  
check6 = 'master_req_chk' not in content
print('Check 6 - master_req_chk removed:', check6)

all_ok = check1 and check2 and check3 and check4 and check4b and check5 and check6
print()
print('ALL CHECKS PASSED' if all_ok else 'SOME CHECKS FAILED')