#!/usr/bin/env python3
"""Writes out the lets of parts/wm/switcher-dream.src's per-window repeat into
parts/wm/switcher-dream.plm: a let per window slot and monitor copy costs the
scene a property each, and the session is near pleamar's 65536.

  python3 tools/expand-lets.py   (after editing the .src; then pleamar --check)
"""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.argv = [sys.argv[0], os.path.join(here, "parts/wm/switcher-dream.src"), os.path.join(here, "parts/wm/switcher-dream.plm")]
import re
T, P = sys.argv[1], sys.argv[2]; s = open(T).read()
i=s.index('            repeat j in 0..16 {\n')+len('            repeat j in 0..16 {\n')
j=s.index('                group {\n                    show: c >= 0',i)
lets=[]
for l in s[i:j].split('\n'):
    l=l.split('//')[0]
    m=re.match(r'\s*let (\w+) = (.*?)\s*$',l)
    if m: lets.append((m.group(1),m.group(2)))
end=s.index('            }\n        }\n        // the chosen window',j)
res={}
for name,expr in lets:
    e=expr
    for n2,v2 in res.items():
        e=re.sub(r'(?<![\w.$])%s(?![\w.])'%n2,'('+v2+')',e)
    res[name]=e
body=s[j:end]
for name in [n for n,_ in lets][::-1]:
    body=re.sub(r'(?<![\w.$])%s(?![\w.])'%name,'('+res[name]+')',body)
s=s[:i]+'                // (written out, not as lets: a let per window and monitor copy\n                // was more than the scene has room for; the readable source is\n                // parts/wm/switcher-dream.src, tools/expand-lets.py)\n'+body+s[end:]
open(P,'w').write(s)
print([n for n,_ in lets])
