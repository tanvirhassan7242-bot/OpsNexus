import os, sys

proj = r"E:\My Data Base My Work\OPS Nexus-project"

print("Project exists:", os.path.exists(proj))

if os.path.exists(proj):
    try:
        files = os.listdir(proj)
        print("\nTop-level items:", files[:30])
    except Exception as e:
        print("Error listing:", e)
    
    keyFiles = ['package.json', 'app.py', 'requirements.txt', 'config.py', 'models.py']
    for f in keyFiles:
        fullPath = os.path.join(proj, f)
        print(f + ":", os.path.exists(fullPath))
    
    # Check subdirectories
    try:
        dirs = [d for d in os.listdir(proj) if os.path.isdir(os.path.join(proj, d))]
        print("\nDirectories:", dirs[:20])
    except Exception as e:
        print("Error listing dirs:", e)
    
    # Check static directory
    staticDir = os.path.join(proj, 'static')
    if os.path.exists(staticDir):
        try:
            staticFiles = os.listdir(staticDir)
            print("\nStatic files:", staticFiles[:20])
        except Exception as e:
            print("Error listing static:", e)
    
    # Check templates directory
    templatesDir = os.path.join(proj, 'templates')
    if os.path.exists(templatesDir):
        try:
            templateFiles = os.listdir(templatesDir)
            print("\nTemplate files:", templateFiles[:20])
        except Exception as e:
            print("Error listing templates:", e)
    
    # Check android directory
    androidDir = os.path.join(proj, 'android')
    print("Android dir exists:", os.path.exists(androidDir))
    
    # Check for releases directory
    releasesDir = os.path.join(proj, 'static', 'releases')
    print("Releases dir exists:", os.path.exists(releasesDir))