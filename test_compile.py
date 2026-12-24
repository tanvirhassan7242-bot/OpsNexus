code = 'hello '
code += '''world'''
print('code:', repr(code))

# Now test with the actual file pattern
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'rb') as f:
    data = f.read()
lines = data.split(b'\n')

# Line 2500 from the file
line2500 = lines[2499].decode('utf-8')
print('Line 2500:', repr(line2500))

# Try to compile just this line in context
# The issue might be the \r at end
stripped = line2500.rstrip('\r')
print('Stripped:', repr(stripped))

try:
    compile(stripped, '<test>', 'exec')
    print('Compiles OK')
except SyntaxError as e:
    print(f'SyntaxError: {e}')