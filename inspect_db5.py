import sqlite3
c = sqlite3.connect('fu_infotech.db')
c.row_factory = sqlite3.Row
cur = c.cursor()

print('=== All requisitions ===')
for r in cur.execute("SELECT * FROM requisitions"):
    print(dict(r))

c.close()