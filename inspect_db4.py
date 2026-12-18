import sqlite3
import json
from datetime import datetime, timedelta

c = sqlite3.connect('fu_infotech.db')
c.row_factory = sqlite3.Row
cur = c.cursor()

# Test query for monthly expense trend
print('=== Monthly expenses by type ===')
for r in cur.execute("""
    SELECT 
        strftime('%Y-%m', created_date) as month,
        type,
        SUM(amount) as total
    FROM requisitions
    WHERE status = 'Approved' AND amount > 0
    GROUP BY strftime('%Y-%m', created_date), type
    ORDER BY month
"""):
    print(dict(r))

print('=== Monthly employee creation ===')
for r in cur.execute("""
    SELECT 
        strftime('%Y-%m', created_date) as month,
        COUNT(*) as count
    FROM employees
    GROUP BY strftime('%Y-%m', created_date)
    ORDER BY month
"""):
    print(dict(r))

print('=== Fund transactions ===')
for r in cur.execute("SELECT * FROM fund_transactions"):
    print(dict(r))

c.close()