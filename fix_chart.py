with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    data = f.read()

# Replace the 4-argument draw call with proper dataset objects
old = "draw('budget_vs_expense', r['budget_vs_expense'].labels, r['budget_vs_expense'].budget, r['budget_vs_expense'].expense)"

new = "draw('budget_vs_expense', r['budget_vs_expense'].labels, [\\n        {data: r['budget_vs_expense'].budget, backgroundColor: ['#10B37F'], borderColor: ['#10B37F']},\\n        {data: r['budget_vs_expense'].expense, backgroundColor: ['#F59E0B'], borderColor: ['#F59E0B']}\\n    ])"

if old in data:
    data = data.replace(old, new)
    with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
        f.write(data)
    print('SUCCESS: Fixed budget_vs_expense draw call')
else:
    print('FAIL: old string not found')
    # Debug
    lines = data.split('\\n')
    for i in range(146210, 146230):
        if i < len(lines):
            print(f'Line {i+1}: {lines[i][:100]}')