with open('app.py', 'r') as f:
    content = f.read()

# Replace the target section - use placeholder for the button
old = """                    </tr>
                '''

# Find and replace - insert serial += 1 after the row closing
new = """                    </tr>
                '''
                serial += 1

        req_bulk_btn_placeholder"""

# But let's just do a simple line insertion
# Let's check what's around line 2726
lines = content.split('\n')
print("Lines around 2726:")
for i in range(2722, 2730):
    if i < len(lines):
        print(f"{i+1}: {repr(lines[i])}")
