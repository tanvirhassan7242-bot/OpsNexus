with open('app.py') as f:
    content = f.read()

# Find the pattern of req['id' in action links around lines 2685-2705
idx = content.find("req['id']")
if idx >= 0:
    # Print context around it
    start = max(0, idx - 200)
    end = min(len(content), idx + 200)
    print("Found req['id'] in file:")
    print(content[start:end])
else:
    print("req['id'] NOT found - checking for other patterns...")
    # Maybe escaped differently
    idx2 = content.find("req[")
    if idx2 >= 0:
        print(f"Found req[ at index {idx2}")
