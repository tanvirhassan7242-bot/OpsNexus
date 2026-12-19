import sqlite3
conn = sqlite3.connect(r'E:\My Data Base My Work\OPS Nexus-project\fu_infotech.db')

# employees sample - use row factory
conn.row_factory = sqlite3.Row
emps = conn.execute('SELECT * FROM employees LIMIT 3').fetchall()
print('=== employees sample ===')
for e in emps:
    print(dict(e))

# requisitions sample
print('\n=== requisitions sample ===')
reqs = conn.execute('SELECT * FROM requisitions LIMIT 3').fetchall()
for r in reqs:
    print(dict(r))

# fund_transactions sample
print('\n=== fund_transactions sample ===')
fts = conn.execute('SELECT * FROM fund_transactions LIMIT 5').fetchall()
for f in fts:
    print(dict(f))

# Get counts
print('\n=== counts ===')
emp_count = conn.execute('SELECT COUNT(*) FROM employees').fetchone()[0]
req_count = conn.execute('SELECT COUNT(*) FROM requisitions').fetchone()[0]
ft_count = conn.execute('SELECT COUNT(*) FROM fund_transactions').fetchone()[0]
print(f'employees: {emp_count}, requisitions: {req_count}, fund_transactions: {ft_count}')

# Get some employee data
print('\n=== employees with data ===')
emps2 = conn.execute('SELECT id, name, balance, used FROM employees').fetchall()
for e in emps2:
    print(e)

# Get requisitions with status
print('\n=== requisitions with status ===')
reqs2 = conn.execute('SELECT id, emp_name, status, amount FROM requisitions').fetchall()
for r in reqs2:
    print(r)

conn.close()