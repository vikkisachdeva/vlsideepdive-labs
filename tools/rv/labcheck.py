"""python3 labcheck.py [module ...] : compile every starter and solution with the local iverilog; starter must not PASS, solution must."""
import sys, os, re, glob, subprocess, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.makedirs('/tmp/rvc', exist_ok=True)
def sim(name, design, tb):
    p = '/tmp/rvc/%s.v' % name
    open(p, 'w').write(design + '\n' + tb)
    r = subprocess.run(['iverilog', '-g2012', '-o', p + 'vp', p], capture_output=True, text=True)
    if r.returncode: return 'COMPILE ERROR\n' + r.stderr[:1200]
    r = subprocess.run(['vvp', p + 'vp'], capture_output=True, text=True, cwd='/tmp/rvc', timeout=120)
    return r.stdout + r.stderr
mods = sys.argv[1:] or [os.path.basename(f)[:-3] for f in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'g_*.py')))]
bad = 0
for m in mods:
    M = importlib.import_module(m)
    for l in M.LABS:
        o1 = sim(l['id'] + '_start', l['design'], l['tb']); o2 = sim(l['id'] + '_sol', l['sol'], l['tb'])
        sp = re.search(r'(^|\n)PASS\b', o1) is not None; so = re.search(r'(^|\n)PASS\b', o2) is not None
        ok = (not sp) and so and 'COMPILE ERROR' not in o1; bad += (not ok)
        print(('OK  ' if ok else 'BAD ') + l['id'])
        if not ok or '-v' in os.environ.get('V', ''):
            print('   starter:', ' | '.join(x for x in o1.split('\n') if re.search('PASS|FAIL|ERROR|error|<--', x))[:500])
            print('   solution:', ' | '.join(x for x in o2.split('\n') if re.search('PASS|FAIL|ERROR|error|<--', x))[:700])
print('all labs OK' if not bad else '%d labs need fixing' % bad)
