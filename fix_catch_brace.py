#!/usr/bin/env python
import py_compile
import re

with open(r"E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py") as f:
    content = f.read()

lines = content.split('\n')

# Fix line 2799: the .catch line needs the } before )) doubled
# From earlier analysis, the py_compile error was at line 2799:
# .catch(()=>Swal.fire({{icon:'error',title:'Error',text:'Failed to reset usage.,confirmButtonColor:#dc2626'}));
# The ^ points to the } before )); 

# We need to change the single } to }} so Python f-string outputs a literal }

# The current pattern in the source: ...confirmButtonColor:#dc2626'});
# We need: ...confirmButtonColor:#dc2626}});

# Strategy: find the .catch line and replace the pattern

for i in range(2793, 2810):
    if i < len(lines):
        line = lines[i]
        stripped = line.rstrip()
        if "#dc2626" in stripped and "Swal.fire" in stripped:
            print("Found .catch line %d: %s" % (i+1, stripped[:100]))
            
            # Check the exact ending
            print("  Stripped last 15: %s" % repr(stripped[-15:]))
            
            # The problem: there's a single } before )); 
            # We need to double it to }}
            
            # From the error analysis, the line has: ...#dc2626'});
            # We need: ...#dc2626}});
            
            # So we need to replace the '})' pattern with '}}}') 
            # But we need to keep the ));
            
            # Let me think about the character positions:
            # If the line ends with '});' (3 chars: ) } )
            # And we want it to end with '}}});' (5 chars: } } } ) )
            
            # Hmm, that doesn't match. Let me re-examine.
            
            # Actually, from the earlier output:
            # Line 2799: .catch(()=>Swal.fire({{icon:'error',title:'Error',text:'Failed to reset usage.,confirmButtonColor:#dc2626'}));
            
            # The JavaScript source has: confirmButtonColor:#dc2626'});
            # The } is at position before ));
            
            # In Python f-string, this single } causes the error
            # We need to write it as }} to output a literal }
            
            # So the Python source should have: confirmButtonColor:#dc2626}});
            # And the output would be: confirmButtonColor:'#dc2626');
            
            # The change: replace the single } with }}
            
            # But in the context of the whole line, we need to be careful
            # The line is: .catch(()=>Swal.fire({{icon:'error',title:'Error',text:'Failed to reset usage.,confirmButtonColor:#dc2626'}));
            
            # Let me just try replacing the pattern '});' with '}}});' on the whole content
            # and see if compilation passes
            
            print("  Trying replacement of }); with }))) . . .")
            
            # Actually, let me just try the direct replacement
            # Replace the specific pattern that causes the error
            
            # From the error, the issue is the } before )); 
            # Let me find its exact position and replace
            
            # Search for the pattern: })) or }); that's the problem
            # The f-string sees the first } as a closing brace
            
            # I'll try: replace the first occurrence of "});" with "}}});"
            # but only in the context of the .catch line
            
            # Let me just do a simple test: replace the pattern in the content
            old_pattern = "});"
            new_pattern = "}}});"
            
            # Count how many times this appears
            count = content.count(old_pattern)
            print("  Total '});' occurrences in file: %d" % count)
            
            # Replace the first occurrence
            new_content = content.replace(old_pattern, new_pattern, 1)
            
            try:
                py_compile.compile(new_content, doraise=True)
                print("  Compilation SUCCESSFUL!")
                content = new_content
                with open(r"E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py", "w") as f:
                    f.write(content)
                print("  File updated successfully")
                break
            except py_compile.PyCompileError as e:
                print("  Compilation FAILED: %s" % str(e).split('\\n')[0])
                # Try without the first replacement, try a different approach
                # Maybe replace the specific .catch line pattern
                
                # Try: replace the specific text around #dc2626
                # The pattern might be different
                
                # Let me check what the actual error line looks like now
                # and try a more targeted fix
                
                # Try replacing just the } character
                # Find the position of the problematic }
                
                # Actually, let me just try a different replacement
                # The error was at line 2799, character pointing to }
                # Let me try replacing the entire .catch line pattern
                
                # From the earlier analysis, the line has:
                # .catch(()=>Swal.fire({{icon:'error',title:'Error',text:'Failed to reset usage.,confirmButtonColor:#dc2626'});
                # We need the } before )) to be }}
                
                # Let me try: replace the pattern "#dc2626'});" with "#dc2626}}});"
                # But that might not be right either
                
                # Let me just print the error and try yet another approach
                print("  Trying alternative approach...")
                
                # Find the .catch line and fix it specifically
                for j in range(i-2, i+2):
                    if 0 <= j < len(lines):
                        nearby = lines[j].rstrip()
                        print("  Line %d: %s" % (j+1, nearby[:80]))
                
                # Try: replace the specific text "#dc2626'});" with "#dc2626}}});"
                alt_pattern = "#dc2626'})"  # or "#dc2626'});
                alt_new = "#dc2626}}});"
                
                if alt_pattern in content:
                    alt_content = content.replace(alt_pattern, alt_new, 1)
                    try:
                        py_compile.compile(alt_content, doraise=True)
                        print("  Alt compilation SUCCESSFUL!")
                        content = alt_content
                        with open(r"E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py", "w") as f:
                            f.write(content)
                        print("  File updated with alt approach")
                        break
                    except py_compile.PyCompileError as e2:
                        print("  Alt compilation also FAILED: %s" % str(e2).split('\\n')[0])
                else:
                    print("  Alt pattern not found")
                
                # If all else fails, let me just try doubling the brace
                # by replacing the specific line
                
                break

print("\n--- Final compilation check ---")
try:
    py_compile.compile(content, doraise=True)
    print("Compilation SUCCESSFUL!")
    with open(r"E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py", "w") as f:
        f.write(content)
    print("File saved")
except py_compile.PyCompileError as e:
    print("Compilation FAILED:")
    print(e)
    # Show the error line
    m = re.search(r'line (\d+)', str(e))
    if m:
        print("Error at line: %s" % m.group(1))