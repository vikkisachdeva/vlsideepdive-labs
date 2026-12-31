"""Add the RISC-V labs to the site indexes, labs.js, lb.js and cache-busting hashes. usage: python3 integrate.py <repo>"""
import json, re, hashlib, glob, os, sys
R = sys.argv[1]; os.chdir(R)
meta = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'labs.json')))
si = json.load(open('share-index.json')); li = json.load(open('lab-index.json'))
for m in meta:
    t = m['title']
    si[m['id']] = {'t': 'rv', 'g': f"{m['group'].split(':')[0]} · Lab {m['n']}", 'n': t, 'u': f"/rv/?lab={m['id']}",
                   'p': ['Debugged a RISC-V design: ' + t, 'Ran the simulator and read the waveform', 'Passed the self-checking testbench'],
                   'q': ['Debug a RISC-V design: ' + t, 'Run the simulator and read the waveform', 'Pass the self-checking testbench'], 'd': 'M'}
    li[m['id']] = 'rv'
json.dump(si, open('share-index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
json.dump(li, open('lab-index.json', 'w'), separators=(',', ':'))
lb = open('lb.js').read()
if 'rv:"#' not in lb:
    lb = lb.replace('soc:"#SoC #AXI #AMBA",', 'soc:"#SoC #AXI #AMBA",rv:"#RISCV #CPUDesign #ComputerArchitecture",', 1)
lb = lb.replace('|cdc|pd|soc|games)\\//', '|cdc|pd|soc|rv|games)\\//')
open('lb.js', 'w').write(lb)
l = open('labs.js').read()
def once(old, new):
    global l
    if new in l: return
    assert l.count(old) == 1, old; l = l.replace(old, new)
N = len(meta)
once('''  { id: "lp", title: "Low power (UPF) labs"''', '''  { id: "rv", title: "RISC-V labs", href: "/rv/", tag: "RISC-V · CPU design · %d labs · quizzes",
    desc: "Build and debug a RISC-V CPU in your browser: instruction fields and immediates, the ALU, assembly programs, single-cycle, multicycle and pipelined processors, forwarding and hazards, and verification. Inspired by Harris and Harris, Digital Design and Computer Architecture: RISC-V Edition." },
  { id: "lp", title: "Low power (UPF) labs"''' % N)
once('soc: "SoC & AXI", lp: "Low power", interview: "Interview Qs"', 'soc: "SoC & AXI", rv: "RISC-V", lp: "Low power", interview: "Interview Qs"')
once('soc: "SoC & AXI", lp: "Low power", iq: "Interview labs"', 'soc: "SoC & AXI", rv: "RISC-V", lp: "Low power", iq: "Interview labs"')
once('''  labById("soc"),
  labById("lp"),''', '''  labById("soc"),
  labById("rv"),
  labById("lp"),''')
open('labs.js', 'w').write(l)
def hsh(p): return hashlib.md5(open(p, 'rb').read()).hexdigest()[:10]
l = open('labs.js').read(); l = re.sub(r'lb\.js\?v=[0-9a-f]+', 'lb.js?v=' + hsh('lb.js'), l); open('labs.js', 'w').write(l)
c = re.sub(r'lb\.js\?v=[0-9a-f]+', 'lb.js?v=' + hsh('lb.js'), open('games/count.js').read()); open('games/count.js', 'w').write(c)
hv = {'app': hsh('verilog/app.js'), 'labs': hsh('labs.js'), 'count': hsh('games/count.js')}
for f in glob.glob('**/*.html', recursive=True):
    if f.startswith(('node_modules', 'tools')): continue
    s = open(f).read(); o = s
    s = re.sub(r'/verilog/app\.js\?v=[0-9a-f]+', '/verilog/app.js?v=' + hv['app'], s)
    s = re.sub(r'/labs\.js\?v=[0-9a-f]+', '/labs.js?v=' + hv['labs'], s)
    s = re.sub(r'/games/count\.js\?v=[0-9a-f]+', '/games/count.js?v=' + hv['count'], s)
    if s != o: open(f, 'w').write(s)
print(hv)
