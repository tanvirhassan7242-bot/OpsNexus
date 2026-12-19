with open('app.py', 'r') as f:
    content = f.read()

# Replace the target section
old = """                    </tr>
                '''

new = """                    </tr>
                '''
                serial += 1

        req_bulk_btn = f'''<button type="button" id="bulkDeleteReqBtn" onclick="submitBulkDelete('bulkDeleteReqForm', 'requisition', 'req-checkbox')" class="btn-danger" style="display: none; padding: 7px 14px; font-weight: bold;">🗑️ Delete Selected</button>''' if perm('requisitions', 'delete') else ""
"""

if old in content:
    content = content.replace(old, new)
    with open('app.py', 'w') as f:
        f.write(content)
    print("✓ Successfully inserted serial += 1")
else:
    print("✗ Old string not found, trying different pattern...")
    # Let me just print the actual content around that area
    idx = content.find("                    </tr>\n                '''\n")
    if idx >= 0:
        print(f"Found at index {idx}")
        print(repr(content[idx:idx+200]))
    else:
        print("Pattern not found at all")
