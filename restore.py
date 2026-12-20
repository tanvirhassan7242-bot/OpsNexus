#!/usr/bin/env python
import shutil
src = r'E:\My Data Base My Work\OPS Nexus-project\app.py.bak_ui_fix'
dst = r'E:\My Data Base My Work\OPS Nexus-project\app.py'
shutil.copy2(src, dst)
print('✓ Restored app.py from clean backup')