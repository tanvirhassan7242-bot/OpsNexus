#!/usr/bin/env python
import sys

with open(r"E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py") as f:
    lines = f.readlines()

# Check lines around 2799
for i in range(2794, 2803):
    if i < len(lines):
        line = lines[i].rstrip()
        # Check what the line ends with
        if "});" in line:
            tail = line[-5:]
            print("Line %d: ends with '});' -> last5:%s" % (i+1, tail))
        if "}}}" in line:
            tail = line[-5:]
            print("Line %d: ends with '}}}' -> last5:%s" % (i+1, tail))
        if ")))" in line:
            tail = line[-5:]
            print("Line %d: ends with ')))' -> last5:%s" % (i+1, tail))

# Now fix line 2799 - the .catch line
# We need to find the line with #dc2626 and fix the single } before ));
for i in range(2794, 2803):
    if i < len(lines):
        line = lines[i]
        stripped = line.rstrip()
        if "#dc2626" in stripped and "})" in stripped:
            print("\nFound target line %d: %s" % (i+1, stripped[:80]))
            print("  Full line %r:" % (line[:100]))
            # The issue: the } before )) needs to be }} for f-string
            # JavaScript we want: ...confirmButtonColor:'#dc2626');
            # Python f-string source needs: ...confirmButtonColor:'#dc2626}});
            # So we need to replace the single } with }}
            
            # Find the position of the } that's causing the issue
            # It's the } before )); 
            # Let me check the exact pattern
            print("  Stripped last 10: %s" % repr(stripped[-10:]))
            # If it ends with '});' we need to change to '}}});' 
            # Wait, let me think about this more carefully
            
            # The f-string error says "single } is not allowed"
            # This means there's a } that Python's f-string parser doesn't understand
            # In an f-string, } must be escaped as }}
            
            # Currently the line has some form of } followed by ));
            # We need to double that }
            
            # Let me just check: does the line end with '});' ?
            if stripped.endswith("});"):
                # Replace the '})' at the end with '}}}'
                # '})' is 2 chars, '}}}' is 3 chars
                # stripped[:-2] removes the last 2 chars ('})')
                # Then add '}}}' (3 chars)
                # Result: everything before '})' + '}}}'
                # But we also need the '))' part
                # Original: ...#dc2626'});
                # We want: ...#dc2626}}});  -> wait that has 3 } then ));
                
                # Actually, let me reconsider. The JavaScript we want to output is:
                # .catch(()=>Swal.fire({{icon:'error',...}););
                # In Python f-string source, to get single } output, we write }}
                # To get single ) output, we write )
                
                # So the Python source should output: .catch(()=>Swal.fire({{icon:'error',...}));
                # The } before )) in JavaScript needs to be }} in Python source
                # And the ) before ; needs to be ) in Python source
                
                # Currently: ...#dc2626'});
                # Python f-string sees: #dc2626, then } starts an expression or closes string
                # Fix: change to ...#dc2626}});
                
                # So: replace the last '})' with '}})'? No...
                # Let me just count: 
                # '});' = ) followed by }
                # We need '}});' = }} followed by )
                
                # So we need to swap: }) -> }})? No...
                
                # OK let me be very precise:
                # If the JavaScript source line is: confirmButtonColor:'#dc2626'});
                # And this is inside a Python f-string...
                # Python reads the f-string and sees: 
                # - '#dc2626' is literal
                # - then } - this is the problem. Is it closing the f-string? Is it an expression?
                # - then )); 
                
                # To make Python output a literal }, we write }} in the source
                # So the Python source should have: confirmButtonColor:'#dc2626}});
                # And the output would be: confirmButtonColor:'#dc2626');
                
                # Currently the source has: confirmButtonColor:'#dc2626'});
                # We need to change it to: confirmButtonColor:'#dc2626}});
                
                # So we replace the '})' with '}}}'? No...
                # '})' has 2 chars, '}}}') has 3 chars... wait.
                
                # Let me just use string replacement
                # The pattern '});' should become '}}});'? No that adds chars
                
                # Actually, I think the issue is simpler. Let me look at what's there
                print("  Stripped: %s" % stripped)
                print("  Last 5: %s" % repr(stripped[-5:]))
                # If last 5 is '});', that's ) followed by }
                # We need the output to have: });  (i.e., ) followed by })
                # In Python f-string, to output }, we write }}
                # So the Python source should have: }}) ? No...
                
                # Ugh, f-strings are confusing. Let me just try the replacement and see
                # if it works by compiling
                
                # Replace the trailing '});' with '}}});' 
                # Wait, that would make it 3 } then ));
                
                # OK I'll just try different approaches and check compilation
                
                # Approach 1: replace '});' with '}}});'
                new1 = stripped.replace("});", "}}});", 1)
                print("  Approach 1 (replace }); with }))); : %s" % new1[-10:]))
                
                # Approach 2: replace the last '}' with '}}' 
                # But only the last one
                # If the line is "...#dc2626'});"
                # And we want "...#dc2626}}});"
                # That changes } to }}} which is wrong
                
                # Let me try: just add one more }
                # If line ends with '});' -> make it '}}});'
                # Actually wait - '});' is 3 chars: ), }
                # '}}});' is 5 chars: } } } );
                
                # Hmm, I think I need to step back. Let me look at the actual compiled output
                # from earlier. The py_compile error was at line 2799:
                # .catch(()=>Swal.fire({{icon:'error',title:'Error',text:'Failed to reset usage.,confirmButtonColor:#dc2626'}));
                # The ^ points to the } before ));
                
                # So the fix is to change that single } to }}
                
                # If the Python source has: confirmButtonColor:'#dc2626}});
                # Then the f-string output would be: confirmButtonColor:'#dc2626');
                
                # Currently the Python source has: confirmButtonColor:'#dc2626'});
                # The } is a single brace in the f-string, causing the error
                
                # So we need to change: ...#dc2626'});
                # To:      ...#dc2626}});
                
                # That means: replace the '})' with '}}}'? No...
                # '})' -> remove ')', add '}}' -> gives '}}' but we also need the ')'
                
                # OK let me think about this differently.
                # The text in the source file is a Python f-string (apparently).
                # The f-string contains JavaScript code.
                # The JavaScript has: confirmButtonColor:'#dc2626'});
                
                # In a Python f-string, { starts an expression and } ends it.
                # So if we have: f"text #dc2626'});" 
                # Python sees: text , then #dc2626' - wait, # is not special in f-strings
                # Actually, the issue is the } character.
                
                # If the f-string is: f"...#dc2626'});"
                # Python parser encounters the } and gets confused because it might think
                # it's closing the f-string or it's an expression.
                
                # The fix: escape the } as }}
                
                # So if the current source has: "...#dc2626'});"
                # We need: "...#dc2626}});"
                
                # The change: replace the single } with }}
                
                # But '});' has } followed by );
                # If we replace } with }}, we get '}});' which has }} followed by );
                # But we want the output to have }); (i.e., } followed by ))
                
                # Wait, I'm confusing myself. Let me just look at the error message again.
                
                # The error was at line 2799:
                # .catch(()=>Swal.fire({{icon:'error',title:'Error',text:'Failed to reset usage.,confirmButtonColor:#dc2626'}));
                #                                          ^
                # The ^ points to the } before )); 
                
                # So in the Python source, that } needs to be }} 
                
                # Currently: ...#dc2626'});
                # Fixed:    ...#dc2626}});
                
                # The difference: one } becomes }} (add one })
                
                # So: stripped = "...#dc2626'});"
                # We need: new = "...#dc2626}});"
                
                # How to get from one to the other?
                # Current: '#dc2626'});'  -> positions: # d c 2 6 2 6 } ) );
                # Target: '#dc2626}});'  -> positions: # d c 2 6 2 6 } } );
                
                # So we need to insert an extra } before the )
                # Or: replace the ) with }});? No...
                
                # Actually: 
                # Current ends with: ...#dc2626'});
                # That's: ... hash dc 2 6 2 6 } ) );
                
                # Target ends with: ...#dc2626}});
                # That's: ... hash dc 2 6 2 6 } } );
                
                # So we're inserting a } before the )
                
                # Current: '});' -> ) followed by }
                # Target: '}});' -> } } followed by );
                
                # Wait, that changes the order! Currently } is after ), in target } are before ));
                
                # Hmm, let me re-examine. The JavaScript we want is:
                # Swal.fire({{icon:'error',...,confirmButtonColor:'#dc2626'});
                # The ); closes the Swal.fire call and the .catch callback.
                
                # In Python f-string source, to output single braces:
                # - {{ outputs {
                # - }} outputs }
                
                # So to output the JavaScript: Swal.fire({{icon:'error',...,confirmButtonColor:'#dc2626'});
                # The Python source needs: Swal.fire({{icon:'error',...,confirmButtonColor:'#dc2626'}});
                # Wait, that would output: Swal.fire({icon:'error',...,confirmButtonColor:'#dc2626});
                
                # Hmm, but the JavaScript has }); at the end, not just ).
                
                # Let me look at the actual error line again from earlier output:
                # Line 2799: .catch(()=>Swal.fire({{icon:'error',title:'Error',text:'Failed to reset usage.,confirmButtonColor:#dc2626'}));
                
                # The JavaScript .catch(()=>Swal.fire(...)); has a closing ); 
                # But the f-string error points to the } before ));
                
                # I think the structure is:
                # .catch(()=>Swal.fire({{icon:'error',...}})); 
                # The first }} closes the {{icon:'error' expression, then )) closes .catch(()=>...)
                
                # But currently it's: .catch(()=>Swal.fire({{icon:'error',...,confirmButtonColor:#dc2626'});
                # The }} after 'error' closes that expression, then we have .title:', which is JavaScript
                # Then at the end: confirmButtonColor:#dc2626'}); 
                # The single } before )) is the problem.
                
                # The fix: change the } to }} so Python outputs a literal }
                
                # So: confirmButtonColor:#dc2626'});
                # becomes: confirmButtonColor:#dc2626}});
                
                # And the output would be: confirmButtonColor:'#dc2626');
                
                # That makes the JavaScript: confirmButtonColor:'#dc2626');
                # Which is correct - it's setting the confirm button color.
                
                # So the fix is: replace the single } with }} 
                
                # In the string '});' -> we need to change to '}}});'? No.
                # '});' has chars: ), }
                # We need '}});' has chars: }, }, );
                
                # So we're moving the } from after ) to before ), and adding another }
                
                # Actually, I think the simplest approach is:
                # Find the pattern and replace it
                
                # Let me just try: replace the last '}' with '}}' 
                # But only if it's the right position
                
                # OK I'll just try the replacement and check if compilation passes
                
                # Replace '});' with '}}});' 
                # Wait, '});' is 3 chars, '}}});' is 5 chars
                # That adds 2 chars, which might not be right
                
                # Let me just try replacing the single } with }}
                # If the line is "...#dc2626'});"
                # And we do .replace("}", "}}", 1) - but that replaces the first }, not the right one
                
                # Actually, let me just count the } characters and figure out the right replacement
                
                # I'll try a different approach: just manually fix based on what we know
                
                # From the analysis, line 2799 needs the } before )) doubled
                # The line currently ends with '});' or similar
                # We need it to end with '}}});' or '}});' 
                
                # Let me just try the simplest thing: replace the occurrence of '});' with '}}});'
                # and see if compilation passes
                
                new_text = stripped.replace("});", "}}});", 1)
                print("  After replace }); with }))); : %s" % new_text[-10:])
                
                # Also try: replace the last '}' with '}}'
                # Find the last } position
                last_brace = stripped.rfind("}")
                if last_brace >= 0:
                    # Replace just that one }
                    # stripped[:last_brace] + '}}' + stripped[last_brace+1:]
                    # But we need to make sure we're replacing the right }
                    new_text2 = stripped[:last_brace] + "}}" + stripped[last_brace+1:]
                    print("  After replace last } with }} : %s" % new_text2[-10:])
                
                break

# Check compilation
import py_compile
try:
    py_compile.compile(r"E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py", doraise=True)
    print("\nCompilation SUCCESSFUL!")
except py_compile.PyCompileError as e:
    print("\nCompilation FAILED:")
    print(e)
    m = __import__('re').search(r'line (\d+)', e.args[0] if e.args else '')
    if m:
        print("Error at line: " + m.group(1))
        lines2 = open(r"E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py").readlines()
        if int(m.group(1)) - 1 < len(lines2):
            print("Problem line: " + lines2[int(m.group(1))-1][:100])