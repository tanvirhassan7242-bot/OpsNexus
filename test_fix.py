#!/usr/bin/env python
# Test fix 3

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    content = f.read()

old = """        # Bulk action button for requisitions
        req_bulk_btn = '<a href="/dashboard?tab=requisitions" style="background: #64748B; color: white; padding: 8px 16px; border-radius: 6px; text-decoration: none; font-size: 13px;">Reset</a>'
        # Bulk action button for requisitions
        <div class="panel">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">
                <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(requisitions)) + ''')</h3>
                <div>''' + req_bulk_btn + '''</div>
            </div>
            <form id="bulkDeleteReqForm" action="/bulk_delete_requisitions" method="POST">
                <table>
                    <thead>
                        <tr>
                            <th style="width: 30px; text-align: center;"><input type="checkbox" id="selectAllReq" onclick="toggleSelectAll(this, 'req-checkbox', 'bulkDeleteReqBtn')>' if perm("""

                            

                        <input type="hidden" name="tab" value="requisitions"></th>
                            <th>ID</th>
                            <th>Employee</th>
                            <th>Request Type</th>
                            <th>Details</th>
                            <th>Status</th>
                            <th style="text-align: right;">Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        ''' + req_rows + '''
                    </tbody>
                </table>
            </form>
        </div>"""

new = """        # Bulk action button for requisitions
        req_bulk_btn = '<a href="/dashboard?tab=requisitions" style="background: #64748B; color: white; padding: 8px 16px; border-radius: 6px; text-decoration: none; font-size: 13px;">Reset</a>'
        # Bulk action button for requisitions
        content_area += '''<div class="panel">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">
                <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(requisitions)) + ''')</h3>
                <div>''' + req_bulk_btn + '''</div>
            </div>
            <form id="bulkDeleteReqForm" action="/bulk_delete_requisitions" method="POST">
                <table>
                    <thead>
                        <tr>
                            <th style="width: 30px; text-align: center;"><input type="checkbox" id="selectAllReq" onclick="toggleSelectAll(this, 'req-checkbox', 'bulkDeleteReqBtn')"></th>
                            <th>ID</th>
                            <th>Employee</th>
                            <th>Request Type</th>
                            <th>Details</th>
                            <th>Status</th>
                            <th style="text-align: right;">Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        ''' + req_rows + '''
                    </tbody>
                </table>
            </form>
        </div>'''"""

print('OLD in content:', old in content)
if old in content:
    print('\nFOUND old pattern - replacing...')
    content = content.replace(old, new)
    print('Replacement done!')
    
    with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print('File written successfully')
else:
    print('\nOLD not found - checking what exists...')
    # Let's find what's on line 2500 area
    lines = content.split('\n')
    for i in range(2496, 2510):
        if 'panel' in lines[i].lower():
            print(f'Line {i+1}: {repr(lines[i][:80])}')