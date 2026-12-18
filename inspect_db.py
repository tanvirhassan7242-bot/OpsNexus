import sqlite3
c = sqlite3.connect('fu_infotech.db')
cur = c.cursor()
print('tables:')
for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'"):
    print(r)
c.close()