with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()
print('Line 2500:', repr(lines[2499][:60]))
print('Line 2501:', repr(lines[2500][:80]))
print('Line 2525:', repr(lines[2524][:80]))
print('Line 2526:', repr(lines[2525][:80]))