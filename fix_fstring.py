with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    content = f.read()

# The problematic line contains: .then(d=>{if(d.ok){Swal.fire({...
# Python sees the first { as f-string start. We need to escape the JavaScript { as {{ 
# but only the JS ones, not Python ones.

# Let's use a regex approach - find the specific pattern and replace
# The pattern is: .then(d=>{if(d.ok){Swal.fire
# We need to change { to {{ and } to }} for the f-string, but keep the JS code intact.

# Actually, the simplest approach: replace the problematic f-string escape
# The JavaScript code has {icon:'success',...} which Python wants to interpret.

# Let me just use string replacement on the exact text
old_pattern = ".then(d=>{if(d.ok){Swal.fire({icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'});"

# We need to escape the opening braces for Python f-string
# But this is tricky because the content has real { } from JS
# The safest: write the whole file using a different method

# Let me just replace the specific line by line number approach
# Find and replace the exact string
if old_pattern in content:
    # Escape { and } that are part of f-string expressions
    # The JavaScript .then(d=>{...} needs the { escaped as {{ in Python
    # But we can't just add {{ because the } also needs escaping
    # Better: use a raw string replacement or write a script
    
    # Let's try replacing just the specific f-string issue
    # The problem is Python f-string sees { after d=> 
    # We need to escape it as {{ 
    new_pattern = ".then(d=>{{if(d.ok}}{{Swal.fire({icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'});"
    
    # Wait, this won't work either because the inner {icon:...} also has braces
    
    # The real issue: the Python f-string in the .py file is interpreting 
    # the first { as an f-string expression start.
    # The content is JavaScript, so we need {{ to print a literal {
    
    # Let me just use a different approach - replace the entire multi-line string
    # that contains this pattern
    
    print("Found pattern, attempting replacement...")
    # Let me just do a simple replace of the problematic section
    # The line number 2796 contains: .then(d=>{if(d.ok){Swal.fire({...
    # We need to escape the braces
    
    # Strategy: replace the specific JavaScript f-string issue
    # In the Python source, we need {{ to get a literal {
    
    # The JavaScript: .then(d=>{if(d.ok){Swal.fire({icon:'success',...
    # In Python f-string to output that JS: .then(d=>{{if(d.ok}}{{Swal.fire({icon:'success',...
    # But the inner {icon:...} also needs escaping...
    
    # Actually, let me re-examine. The error is at line 2781 in the original file context,
    # but after the d3_hero changes, line numbers may have shifted.
    # Let me check the current line number
    
    # Let me just do a character-level replacement
    # Find: .then(d=>{if(d.ok){Swal.fire({icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'});
    # Replace with: .then(d=>{{if(d.ok}}{{Swal.fire({icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'});
    
    # But the inner {icon:...} also has braces that Python would want to escape
    # Hmm, but looking at the error message more carefully:
    # "f-string: expecting a valid expression after '{'" - this is about the first {
    # The inner braces {icon:..., ...} would also cause issues if they're in an f-string expression position
    
    # Actually, in Python f-strings, {xx} works if xx is a valid expression.
    # {icon:'success'} would fail because 'icon:' isn't valid syntax.
    # But {d.ok} would work because d.ok is a valid expression.
    
    # So the fix is: replace { with {{ and } with }} for ALL braces that are part of the JS code
    # But we need to be careful not to break the JS syntax.
    
    # Actually, the simplest fix: just escape the first { that causes the issue
    # The pattern is: .then(d=>{if(d.ok){...
    # We change to: .then(d=>{{if(d.ok){...
    # This makes Python output the literal {{
    
    # But then the inner {icon:...} will still be problematic
    # Unless... Python f-strings only look at the first level?
    # No, they scan for { and } pairs.
    
    # Let me take a completely different approach: 
    # Use raw string or write the JS code differently
    
    # Actually, the best approach is to not use Python f-strings for this section,
    # or to use double braces {{ for all opening braces in JS code blocks.
    
    # Let me just try the simple replace and see if it works
    # I'll replace the whole Swal.fire call section
    
    print("Pattern count:", content.count(old_pattern))
else:
    print("Pattern not found, searching for similar...")
    # Search for the pattern
    import re
    matches = re.findall(r'\.then\(d=>\{if\(d\.ok\)\{Swal\.fire', content)
    print("Matches:", len(matches))
    for m in matches[:3]:
        print("  ", m)
