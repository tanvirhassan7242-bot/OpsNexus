import sqlite3

conn = sqlite3.connect('fu_infotech.db', timeout=10)
# Use INSERT OR IGNORE to not overwrite existing settings
conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('app_version', '1.0.02')")
conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('min_supported_version', '1.0.01')")
conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('force_update', '0')")
conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('release_notes', 'UI refinements, AI Slide fixes, and stability improvements.')")
conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('apk_filename', 'OpsNexus-v1.0.02.apk')")
conn.commit()
# Verify
cursor = conn.execute("SELECT key, value FROM settings WHERE key IN ('app_version', 'min_supported_version', 'force_update', 'release_notes', 'apk_filename')")
for row in cursor.fetchall():
    print(row)
conn.close()
print("\nDatabase initialized successfully.")