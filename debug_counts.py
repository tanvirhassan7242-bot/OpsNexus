with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    c = f.read()

print("req_filter_button_html count:", c.count("req_filter_button_html"))
print("master_req_chk count:", c.count("master_req_chk"))
# Check where they appear
import re
for m in re.finditer("req_filter_button_html", c):
    print(f"  req_filter_button_html at pos {m.start()}")
for m in re.finditer("master_req_chk", c):
    print(f"  master_req_chk at pos {m.start()}")