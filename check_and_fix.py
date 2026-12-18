#!/usr/bin/env python
import sys

with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    lines = f.readlines()

# Check lines around 2799
for i in range(2794, 2803):
    if i < len(lines):
        line = lines[i].rstrip()
        # Check what the line ends with
        if '});' in line:
            print(f"Line {i+1}: ends with '});' -> last5:{line[-5:]}")
        if '}}}' in line:
            print(f"Line {i+1}: ends with '}}}' -> last5:{line[-5:]}")
        if '}})' in line:
            print(f"Line {i+1}: ends with '}})' -> last5:{line[-5:]}")

# Now fix line 2799 - the .catch line
# We need to find the line with #dc2626 and fix the single } before ));
for i in range(2794, 2803):
    if i < len(lines):
        line = lines[i]
        stripped = line.rstrip()
        if '#dc2626' in stripped and '})' in stripped:
            print(f"\nFound target line {i+1}: {stripped[:80]}")
            # Replace the '})' at the end with '}}}'
            # But we need to be careful - '})' might not be at the very end
            # We need to replace the pattern that causes the f-string error
            # The f-string error is about a single '}' 
            # So we need to double it to '}}'
            
            # Let me check: if the line is "...#dc2626'});"
            # We need it to be "...#dc2626}}});" 
            # Wait, that doesn't make sense for the f-string
            
            # Actually, the JavaScript we want:
            # .catch(()=>Swal.fire({{icon:'error',title:'Error',text:'Failed to reset usage.,confirmButtonColor:'#dc2626'}));
            
            # In Python f-string source, to output single braces:
            # {{ -> output {
            # }} -> output }
            
            # So the Python source should have:
            # .catch(()=>Swal.fire({{icon:'error',title:'Error',text:'Failed to reset usage.,confirmButtonColor:'#dc2626'}}));
            
            # The current line has: .catch(()=>Swal.fire({{icon:'error',title:'Error',text:'Failed to reset usage.,confirmButtonColor:'#dc2626'}));
            # The single } before )) needs to become }} 
            
            # So: replace the } before )); with }})
            # Actually, let me look at what's there
            print(f"  stripped ends with: {repr(stripped[-10:])}")
            # The issue is the } before )); 
            # We need to change })) to }}}); 
            # Wait no - we need to output single } and single )
            
            # In Python f-string:
            # }} outputs }
            # ) outputs )
            
            # So to get JavaScript: ...confirmButtonColor:'#dc2626');}
            # We need Python source: ...confirmButtonColor:'#dc2626}});
            
            # Hmm, that adds an extra }
            # Let me think again...
            
            # The f-string error: "f-string: single '}' is not allowed"
            # This means there's a } that Python doesn't know how to handle
            # In an f-string, } must be escaped as }}
            
            # So if the JavaScript has: confirmButtonColor:'#dc2626'});
            # And this is inside a Python f-string, Python sees the first } as the f-string closer
            # To make Python output a literal }, we write }}
            
            # So the Python source should have: confirmButtonColor:'#dc2626}});
            # And the output would be: confirmButtonColor:'#dc2626');
            
            # Currently the source has: confirmButtonColor:'#dc2626'});
            # Python sees: '#dc2626' then } then )); 
            # The } starts an f-string expression or closes the string
            
            # Fix: change the } before )) to }}
            
            old_text = stripped
            # Find the position of the problematic }
            # It's the } before )); 
            # Let me just replace the last '})' with '}}}'
            # Actually, we need to understand the exact text
            
            # Let me just print the raw line and figure it out
            print(f"  Full line {i+1}: {repr(line[:100])}")
            break

print("\nDone checking")