"""Update cache-busting hashes after changing the Low power labs. usage: python3 tools/lp/integrate.py (from the repo root)"""
import hashlib, re, glob
def hsh(p): return hashlib.md5(open(p, 'rb').read()).hexdigest()[:10]
l = open('labs.js').read(); l = re.sub(r'lb\.js\?v=[0-9a-f]+', 'lb.js?v=' + hsh('lb.js'), l); open('labs.js', 'w').write(l)
c = re.sub(r'lb\.js\?v=[0-9a-f]+', 'lb.js?v=' + hsh('lb.js'), open('games/count.js').read()); open('games/count.js', 'w').write(c)
hv = {'labs': hsh('labs.js'), 'count': hsh('games/count.js')}
for f in glob.glob('**/*.html', recursive=True):
    if f.startswith(('node_modules', 'tools')): continue
    s = open(f).read(); o = s
    s = re.sub(r'/labs\.js\?v=[0-9A-Za-z]+', '/labs.js?v=' + hv['labs'], s)
    s = re.sub(r'/games/count\.js\?v=[0-9a-f]+', '/games/count.js?v=' + hv['count'], s)
    if s != o: open(f, 'w').write(s)
s = open('lp/index.html').read()
for name in ['engine', 'labs-data', 'app']:
    s = re.sub(r'(["/]%s\.js\?v=)[0-9A-Za-z]+' % re.escape(name), r'\g<1>' + hsh('lp/%s.js' % name), s)
open('lp/index.html', 'w').write(s)
print(hv)
