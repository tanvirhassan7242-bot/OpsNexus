#!/usr/bin/env python
# Test triple-quoted string syntax

# Test 1: Basic triple-quoted string
code1 = '<div class="panel">content</div>'
print('Test 1 basic:', code1)

# Test 2: Triple-quoted string split across lines with content_area +
# The key insight: content_area += '''...'''
# The ''' must be on the same line as content_area +, right after the +
# OR on the next line starting with '''

# Test A: ''' right after content_area +
code2 = 'content_area +</div>\'\'\'>'  # This has </div> then ''' 
print('Test 2a:', repr(code2))

# Test B: content_area + followed by triple quotes on same line
code3 = 'content_area +</div>'''  # content_area + then then three single quotes
print('Test 3:', repr(code3))

# Test C: Proper multi-line triple-quoted string
code4 = '''<div class="panel">
    content
</div>'''
print('Test 4:', code4[:30])

# Test D: What happens when ''' appears inside a triple-quoted string?
# It closes the string
code5 = 'hello ''' 'world'
print('Test 5a:', repr(code5))  # This will have a syntax error at runtime

# Test E: Using \\\'\'\' to include literal triple quotes inside
# Not directly testable in source, but ''' in middle is OK if not at start
import warnings
warnings.filterwarnings('ignore')

# Test F: The actual pattern - content_area += ''' wrapper
# Let me test compiling a full function
try:
    code = compile("content_area += '''\n<div class=\"panel\">\n    content\n</div>\n'''", 'test', 'exec')
    print('Test F: compile OK - full triple-quoted string works')
except SyntaxError as e:
    print('Test F error:', e)

# Test G: Triple-quoted string with inner ''' that's not at line start
# In Python, ''' in the middle of a string is fine as long as it doesn't form a delimiter
# Let me test: ''' + variable + ''' inside a '''...'''
# Actually this is tricky. Let me just test what the compiler says
code6 = 'x = ''' + '''y'''  # This has ''' + ''' which is 5 single quotes total
print('Test 6:', repr(code6[:20]))

# Test H: The pattern we need - wrapping HTML in content_area += '''...'''
# The HTML content should NOT contain literal ''' that would close the string
# Let me test with content that has no '''
code7 = '''<div>
    <h3>Test</h3>
</div>'''
print('Test 7: compile OK' if compile(code7, 'test7', 'exec') else 'Test 7: compile FAILED')

# Test I: content_area += ''' with the wrapper starting on the same line
# The line in the .py file should be: content_area +</div>'''
# followed by content, then closing ''' later
# Let me test this specific pattern
code8 = 'content_area +</div>\'\'\'>\n Some code here ''' 
print('Test 8:', repr(code8[:30]))

print('\\nAll tests complete')