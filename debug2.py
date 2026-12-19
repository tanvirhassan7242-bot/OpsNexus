import sqlite3
conn = sqlite3.connect(r'E:\My Data Base My Work\OPS Nexus-project\fu_infotech.db')

# employees schema
print('=== employees schema ===')
employees_table = conn.execute("PRAGMA table_info(employees)").fetchall()
for col in employees_table:
    print(col)

print('\n=== employees sample ===')
emps = conn.execute('SELECT * FROM employees LIMIT 3').fetchall()
for e in emps:
    print(dict(e))

# requisitions schema
print('\n=== requisitions schema ===')
req_table = conn.execute("PRAGMA table_info(requisitions)").fetchall()
for col in req_table:
    print(col)

print('\n=== requisitions sample ===')
reqs = conn.execute('SELECT * FROM requisitions LIMIT 3').fetchall()
for r in reqs:
    print(dict(r))

# fund_transactions schema
print('\n=== fund_transactions schema ===')
ft_table = conn.execute("PRAGMA table_info(fund_transactions)").fetchall()
for col in ft_table:
    print(col)

print('\n=== fund_transactions sample ===')
fts = conn.execute('SELECT * FROM fund_transactions LIMIT 5').fetchall()
for f in fts:
    print(dict(f))

conn.close()