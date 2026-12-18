with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    content = f.read()

# The exact old string (raw, with proper escaping)
old = ".then(d=>{if(d.ok){Swal.fire({icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'});"

# The new string with escaped braces
# {{ produces literal {, }} produces literal }
new = ".then(d=>{{if(d.ok}}{{Swal.fire({icon:'success',title:'Usage reset',text:'Your daily usage has been reset to 0.',confirmButtonColor:'#2563EB'});"

print("Old pattern found:", old in content)
print("New pattern:", new[:50])

if old in content:
    content = content.replace(old, new)
    with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', 'w') as f:
        f.write(content)
    print('Replaced successfully')
else:
    print('Pattern NOT found - searching for variations')
    # Check if there's a different version
    import re
    matches = re.findall(r'\.then\(d=>\{[^}]*if\(d\.ok\)[^}]*Swal\.fire', content)
    print("Matches:", matches[:3])
