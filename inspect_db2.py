import sqlite3
c = sqlite3.connect('fu_infotech.db')
cur = c.cursor()
print('=== fund_transactions ===')
for r in cur.execute("PRAGMA table_info(fund_transactions)"):
    print(r)
print('=== fund_ledger ===')
for r in cur.execute("PRAGMA table_info(fund_ledger)"):
    print(r)
print('=== settings ===')
for r in cur.execute("PRAGMA table_info(settings)"):
    print(r)
c.close()