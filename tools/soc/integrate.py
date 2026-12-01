"""Add the SoC & AXI labs to the site indexes, labs.js, lb.js and cache-busting hashes. usage: python3 integrate.py <repo>"""
import json, re, hashlib, glob, os, sys
R = sys.argv[1]; os.chdir(R)
meta = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'labs.json')))
si = json.load(open('share-index.json')); li = json.load(open('lab-index.json'))
for m in meta:
    t = m['title']
    si[m['id']] = {'t': 'soc', 'g': f"{m['group'].split(':')[0]} · Lab {m['n']}", 'n': t, 'u': f"/soc/?lab={m['id']}",
                   'p': ['Fixed a real SoC block: ' + t, 'Ran the simulator and read the waveform', 'Passed the self-checking testbench'],
                   'q': ['Fix a real SoC block: ' + t, 'Run the simulator and read the waveform', 'Pass the self-checking testbench'], 'd': 'M'}
    li[m['id']] = 'soc'
json.dump(si, open('share-index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
json.dump(li, open('lab-index.json', 'w'), separators=(',', ':'))
lb = open('lb.js').read()
if 'soc:"#' not in lb:
    lb = lb.replace('iq:"#InterviewPrep #VLSI",', 'iq:"#InterviewPrep #VLSI",soc:"#SoC #AXI #AMBA",', 1)
lb = lb.replace('|cdc|pd|games)\\//', '|cdc|pd|soc|games)\\//')
open('lb.js', 'w').write(lb)
l = open('labs.js').read()
def once(old, new):
    global l
    if new in l: return
    assert l.count(old) == 1, old; l = l.replace(old, new)
once('''  { id: "interview", title: "Interview questions by company"''', '''  { id: "soc", title: "SoC & AXI labs", href: "/soc/", tag: "SoC architecture · AXI · 18 labs · quizzes",
    desc: "SoC architecture hands-on: memory maps and boot, AHB-Lite pipelining and wait states, UART baud, NVIC priorities, AXI handshakes, bursts, WSTRB, IDs, arbiters, an AXI-Lite register block and a mini-SoC bring-up." },
  { id: "interview", title: "Interview questions by company"''')
once('pd: "Physical design", interview:', 'pd: "Physical design", soc: "SoC & AXI", interview:')
once('''  labById("pd"),
];''', '''  labById("pd"),
  labById("soc"),
];''')
once('''    "interview-labs": ["all certificate courses"''', '''    soc: ["SoC Architecture and AXI", "https://www.udemy.com/course/soc-architecture-and-axi-zero-to-hero/?referralCode=99CE499BEAF33A9D5251"],
    "interview-labs": ["all certificate courses"''')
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
