#!/usr/bin/env python
import shutil
src = r'E:\My Data Base My Work\OPS Nexus-project\app.py.bak'
dst = r'E:\My Data Base My Work\OPS Nexus-project\app.py.bak_ui_fix'
shutil.copy2(src, dst)
print('✓ Backed up app.py to app.py.bak_ui_fix')