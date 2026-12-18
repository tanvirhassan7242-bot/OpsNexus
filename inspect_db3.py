import sqlite3
c = sqlite3.connect('fu_infotech.db')
cur = c.cursor()
print('=== settings values ===')
for r in cur.execute("SELECT * FROM settings"):
    print(r)
print('=== fund_transactions sample ===')
for r in cur.execute("SELECT * FROM fund_transactions LIMIT 10"):
    print(r)
print('=== fund_ledger sample ===')
for r in cur.execute("SELECT * FROM fund_ledger LIMIT 10"):
    print(r)
c.close()