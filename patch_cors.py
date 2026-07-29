import os
import glob

services = glob.glob('services/*/src/*/app/main.py')
for fpath in services:
    with open(fpath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    if 'CORSMiddleware' in content:
        continue
        
    print(f'Patching {fpath}')
    
    # 1. Add imports
    if 'from fastapi.middleware.cors import CORSMiddleware' not in content:
        content = content.replace('from fastapi import', 'from fastapi.middleware.cors import CORSMiddleware\nfrom fastapi import')
    if 'from ai_resume_c11.config import settings as c11_settings' not in content:
        content = content.replace('from fastapi import', 'from ai_resume_c11.config import settings as c11_settings\nfrom fastapi import')
        
    # 2. Add middleware after app = FastAPI
    middleware_code = """
app.add_middleware(
    CORSMiddleware,
    allow_origins=c11_settings.get_cors_origins_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)
"""
    if 'app.add_middleware' not in content:
        lines = content.splitlines()
        for i, line in enumerate(lines):
            if line.startswith('app = FastAPI('):
                lines.insert(i+1, middleware_code)
                break
        content = '\n'.join(lines)
        
    with open(fpath, 'w', encoding='utf-8') as f:
        f.write(content)
print('Done!')
