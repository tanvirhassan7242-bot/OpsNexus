with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    data = f.read()

# The old block: master_req_chk on its own line, then req_filter_button_html
old = """        master_req_chk = f'<input type="checkbox" id="selectAllReq" onclick="toggleSelectAll(this, \\'req-checkbox\\', \\'bulkDeleteReqBtn\\')>' if perm(\n\n        req_filter_button_html = '''\n        <div style=\"position: relative; display: inline-block;\">\n            <button type=\"button\" id=\"filterBtn\" onclick=\\\"toggleFilterCalendar(event)\\\" style=\"background: #2563EB; color: white; padding: 8px 16px; border-radius: 6px; border: none; font-size: 14px; font-weight: bold; cursor: pointer; display: inline-flex; align-items: center; gap: 6px;\">\n                🔍 Filter\n            </button>\n            <div id=\"filterCalendarBox\" class=\"filter-dropdown-box\">\n                <h4 style=\"margin-top: 0; font-size: 14px; color: #1e293b; border-bottom: 1px solid #e2e8f0; padding-bottom: 6px;\">Filter by Date Range</h4>\n                <form method=\"GET\" action=\"/dashboard\" style=\"display: flex; flex-direction: column; gap: 10px;\">\n                    <input type=\"hidden\" name=\"tab\" value=\"requisitions\">\n                    <div>\n                        <label style=\"font-size: 11px; color: #64748b; display: block;\">From Date</label>\n                        <input type=\"date\" name=\"from_date\" value=\"''' + from_date + '''" style=\"margin-top: 0; padding: 6px;\">\n                    </div>\n                    <div>\n                        <label style=\"font-size: 11px; color: #64748b; display: block;\">To Date</label>\n                        <input type=\"date\" name=\"to_date\" value=\"''' + to_date + '''" style=\"margin-top: 0; padding: 6px;\">\n                    </div>\n                    <div style=\"display: flex; justify-content: space-between; margin-top: 5px;\">\n                        <button type=\"submit\" style=\"padding: 6px 12px; font-size: 13px;\">Apply Filter</button>\n                        <a href=\"/dashboard?tab=requisitions\" style=\"font-size: 13px; color: #64748b; text-decoration: none; align-self: center;\">Reset</a>\n                    </div>\n                </form>\n            </div>\n        </div>\n        '''\n\n        # Popup for \"no data\" in requisitions filter (was missing in the original)"""

new = """        # Filter controls are now in the hero banner\n\n        # Popup for \"no data\" in requisitions filter (was missing in the original)"""

if old in data:
    data = data.replace(old, new)
    with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w') as f:
        f.write(data)
    print("Successfully removed req_filter_button_html block")
else:
    print("old string not found")
    # Debug: find exact lines
    lines = data.split('\n')
    for i in range(2233, 2265):
        if i < len(lines):
            print(f"{i+1}: {repr(lines[i][:80])}")