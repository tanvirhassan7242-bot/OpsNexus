import sqlite3
conn = sqlite3.connect(r'E:\My Data Base My Work\OPS Nexus-project\fu_infotech.db')
t = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
print('Tables:', [x[0] for x in t])
conn.close()