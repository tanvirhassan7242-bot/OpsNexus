#!/usr/bin/env python
# Test triple-quoted string with content_area + pattern

# Test: content_area +'''<div class="panel">
# This should open the triple-quoted string after content_area +

# Test A: The pattern on a single line (would be part of a multi-line string)
code_a = 'content_area +</div>\'\'\'>' 
print('Test A repr:', repr(code_a))

# Test B: Multi-line triple-quoted string starting after content_area +
# The ''' must be right after content_area +, not after </div>
try:
    # This is what we want the .py file to have:
    #     content_area +'''<div class="panel">
    # content...
    # </div>'''
    code_b = 'content_area +</div>\'\'\'>\n Some code'
    print('Test B:', repr(code_b[:40]))
except SyntaxError as e:
    print('Test B error:', e)

# Test C: Actual compilation test - multi-line string with content_area +
# Simulating what the .py file would look like
sample = '''content_area += '''<div class="panel">
    <h3>Test</h3>
</div>'''
try:
    compile(sample, 'test', 'exec')
    print('Test C: compile OK')
except SyntaxError as e:
    print('Test C error:', e)

# Test D: Multi-line version where HTML content spans many lines
# This is closer to what we need
sample2 = '''content_area += '''<div class="panel">
    <div style="color: red;">
        <h3>Office Requisition List</h3>
        <div>Button</div>
    </div>
</div>
    <form>
        <table>
            <tr><th>ID</th></tr>
        </table>
    </form>
</div>'''
try:
    compile(sample2, 'test2', 'exec')
    print('Test D: compile OK - multi-line triple-quoted string works')
except SyntaxError as e:
    print('Test D error:', e)

# Test E: What about the inner ''' that was in the original code?
# Inside a '''...''' string, ''' in the middle causes issues
# But ''' not at line start is usually OK
# Let me test
try:
    # This has ''' in the middle - will it close the string?
    code_e = 'x = ''' + '''y'''  # 5 single quotes total
    print('Test E:', repr(code_e))
    compile(code_e, 'test_e', 'exec')
    print('Test E: compile OK')
except SyntaxError as e:
    print('Test E error:', e)

# Test F: The actual pattern we need - wrapping the panel
# The key: ''' opens the string, content inside, ''' closes it
# Inner ''' in the content need to be removed or handled
sample3 = '''content_area += '''<div class="panel">
    <h3>Office Requisition List (' + str(n) + ')</h3>
    <div>Button</div>
</div>'''
try:
    compile(sample3, 'test3', 'exec')
    print('Test F: compile OK - no inner triple-quotes')
except SyntaxError as e:
    print('Test F error:', e)

print('\\nAll tests complete')