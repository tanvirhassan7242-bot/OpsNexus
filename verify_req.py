with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    content = f.read()

# Check 1: requisitions tuple has no 'Submit'
if "'requisitions': ('', '', '', 'Requisition', None)" in content:
    print('OK: requisitions tuple has None (Submit removed)')
else:
    print('FAIL: requisitions tuple not fixed')

# Check 2: d3_hero has conditional icon/title
if 'icon_html' in content and 'title_html' in content:
    print('OK: d3_hero has conditional icon/title')
else:
    print('FAIL: d3_hero missing conditional icon/title')

# Check 3: requisitions toolbar HTML
if 'toolbar_html = \"<div class\" in content or \"toolbar_html = '<div class\" in content:
    print('OK: requisitions toolbar HTML found')
else:
    print('FAIL: requisitions toolbar HTML not found')

# Check 4: Filter and +Add New Requisition in requisitions toolbar
if '🔍 Filter' in content:
    print('OK: Filter button found in content')
else:
    print('FAIL: Filter button not found')

if '+ Add New Requisition' in content:
    print('OK: + Add New Requisition found in content')
else:
    print('FAIL: + Add New Requisition not found')

# Check 5: Filter and Add New Requisition removed from separate row
if 'req_filter_button_html' in content:
    print('FAIL: req_filter_button_html still present')
else:
    print('OK: req_filter_button_html removed')

# Check 6: master_req_chk removed
if 'master_req_chk' in content:
    print('FAIL: master_req_chk still present')
else:
    print('OK: master_req_chk removed')