with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    data = f.read()

# Fix 1: Replace req_filter_button_html reference with inline filter button HTML
# The reference is at line 2401: ''' + req_filter_button_html + '''
old1 = "''' + req_filter_button_html + '''"
new1 = '''<div style="position: relative; display: inline-block;">\n            <button type="button" id="filterBtn" onclick="toggleFilterCalendar(event)" style="background: #2563EB; color: white; padding: 8px 16px; border-radius: 6px; border: none; font-size: 14px; font-weight: bold; cursor: pointer; display: inline-flex; align-items: center; gap: 6px;">\n                🔍 Filter\n            </button>\n            <div id="filterCalendarBox" class="filter-dropdown-box">\n                <h4 style="margin-top: 0; font-size: 14px; color: #1e293b; border-bottom: 1px solid #e2e8f0; padding-bottom: 6px;">Filter by Date Range</h4>\n                <form method="GET" action="/dashboard" style="display: flex; flex-direction: column; gap: 10px;">\n                    <input type="hidden" name="tab" value="requisitions">\n                    <div>\n                        <label style="font-size: 11px; color: #64748b; display: block;">From Date</label>\n                        <input type="date" name="from_date" value="''' + from_date + '''" style="margin-top: 0; padding: 6px;">\n                    </div>\n                    <div>\n                        <label style="font-size: 11px; color: #64748b; display: block;">To Date</label>\n                        <input type="date" name="to_date" value="''' + to_date + '''" style="margin-top: 0; padding: 6px;">\n                    </div>\n                    <div style="display: flex; justify-content: space-between; margin-top: 5px;">\n                        <button type=\"submit\" style=\"padding: 6px 12px; font-size: 13px;\">Apply Filter</button>\n                        <a href=\"/dashboard?tab=requisitions\" style=\"font-size: 13px; color: #64748b; text-decoration: none; align-self: center;\">Reset</a>\n                    </div>\n                </form>\n            </div>\n        </div>'''

if old1 in data:
    data = data.replace(old1, new1)
    print("Fixed req_filter_button_html reference")
else:
    print("old1 not found")

# Fix 2: Replace master_req_chk reference with inline checkbox HTML
# The reference is around line 2417
old2 = "''' + master_req_chk + '''"
new2 = '''<input type="checkbox" id="selectAllReq" onclick="toggleSelectAll(this, \\'req-checkbox\\', \\'bulkDeleteReqBtn\\')>' if perm(\n

        <input type="hidden" name="tab" value="requisitions">'''

if old2 in data:
    data = data.replace(old2, new2)
    print("Fixed master_req_chk reference")
else:
    print("old2 not found")

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w') as f:
    f.write(data)
print("Done fixing references")