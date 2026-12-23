import sqlite3
conn = sqlite3.connect('fu_infotech.db', timeout=10)
cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = [row[0] for row in cursor.fetchall()]
print("All tables:", tables)
conn.close()