"""One-time: copy local fu_infotech.db into Turso.
Usage:  pip install libsql
        set TURSO_DATABASE_URL=libsql://...  and  TURSO_AUTH_TOKEN=...
        python migrate_to_turso.py fu_infotech.db
"""
import os, sys, sqlite3, libsql
src = sqlite3.connect(sys.argv[1] if len(sys.argv) > 1 else 'fu_infotech.db')
dst = libsql.connect('migrate_tmp.db', sync_url=os.environ['TURSO_DATABASE_URL'],
                     auth_token=os.environ['TURSO_AUTH_TOKEN'])
dst.sync()
n = 0
for line in src.iterdump():
    if line.startswith(('BEGIN', 'COMMIT')):
        continue
    try:
        dst.execute(line); n += 1
    except Exception as e:
        print('skip:', line[:80], '->', e)
dst.commit(); dst.sync()
print('done, statements:', n)
