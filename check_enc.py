import sys
with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'rb') as f:
    data = f.read()
non_ascii = [(i, b) for i, b in enumerate(data) if b >= 128]
print(f'Total non-ASCII bytes: {len(non_ascii)}')
for idx, b in non_ascii[:20]:
    line = data[:idx].count(b'\n') + 1
    print(f'  Byte {idx} (line {line}): 0x{b:02x} = {chr(b) if 32 <= b < 127 else "?"}')