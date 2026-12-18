#!/usr/bin/env python
with open(r'E:\\My Data Base My Work\\OPS Nexus-project\\OpsNexus\\app.py') as f:
    content = f.read()

# Fix the .catch line: change })) to }}}); 
# The current text contains: confirmButtonColor:'#dc2626'}));
# We need: confirmButtonColor:'#dc2626'}});

# Use a raw string approach - find the exact pattern
# The .catch line has: .catch(()=>Swal.fire({{icon:'error',title:'Error',text:'Failed to reset usage.,confirmButtonColor:'#dc2626'}));
# We need: .catch(()=>Swal.fire({{icon:'error',title:'Error',text:'Failed to reset usage.,confirmButtonColor:'#dc2626'}}));

# Let me find the pattern by looking for '#dc2626' followed by })
import re
# Find the .catch line section
matches = list(re.finditer(r"#'dc2626'\)", content))
print(f"Found {len(matches)} matches for #dc2626')} pattern")

# Actually, let me just search for the specific text
if "#dc2626'});" in content:
    print("Found #dc2626'}; pattern")
    # Replace })) with }}}); 
    # Wait, we need to be more precise
    # The pattern is: ;\'dc2626\'));  or similar
    # Let me just do a character-by-character approach
    
# Let me just read the exact line and fix it
lines = content.split('\n')
for i, line in enumerate(lines):
    if '#dc2626' in line and '});' in line:
        print(f'Line {i+1}: {line[:80]}...')
        # This line has a single } before ));
        # We need to change the } to }}
        # The line ends with '});' or similar
        stripped = line.rstrip()
        if stripped.endswith('});'):
            # Replace the last '})' with '}}}'
            new_stripped = stripped[:-2] + '}}}'  # Remove '})' (2 chars), add '}}}' (3 chars)
            # Actually, '})' -> remove 2 chars, add 3 chars = add one }
            # But we need '}}}' which is 3 closing braces
            # Original has '})' - that's 2 chars
            # We need '}}}' - that's 3 chars
            # So: stripped[:-2] gives us everything before '})', then add '}}}'
            # Wait, stripped[:-2] removes the last 2 chars ('})'), then we add '}}}'
            # That gives us ... + '}}}' which has 3 } but we also need the ))
            # Hmm, let me think differently
            
            # Original: ...confirmButtonColor:'#dc2626'});
            # We want: ...confirmButtonColor:'#dc2626'}});
            # So we need to replace the '})' at the end with '}}}'
            # But '})' is 2 chars, '}}}' is 3 chars
            # So: new = stripped[:-2] + '}}}' 
            # This removes '})' and adds '}})' - wait no
            
            # Let me just check: if the line is "...#dc2626'});"
            # stripped[:-2] = "...#dc2626" (removes '})')
            # Then add '}}}' = "...#dc2626}}}"
            # But we want "...#dc2626}}});" - with ))
            
            # Actually, the pattern in the f-string error is just the single }
            # The JavaScript we want to output is: ...confirmButtonColor:'#dc2626');
            # In Python source, we need: ...confirmButtonColor:'#dc2626'}});
            
            # So the } before )) needs to become }})
            # Wait no - in Python f-string, } is the closing brace
            # To output a single }, we write }}
            # To output a single ), we write )
            
            # So if the JavaScript is: Swal.fire({{icon:'error',...}););
            # In Python source with f-string, we need: Swal.fire({{icon:'error',...}}));
            
            # Hmm, this is confusing. Let me just check what the error says
            pass
        elif stripped.endswith('})'):
            new_stripped = stripped[:-2] + '}}'
            lines[i] = new_stripped + '\n' if not line.endswith('\n') else new_stripped
            print(f"Fixed line {i+1}")
            break

with open(r'E:\\My Data Base My Work\\OPS Nexus-project\\OpsNexus\\app.py', 'w') as f:
    f.writelines(lines)
print("Saved")