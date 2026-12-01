"""Inject the SoC & AXI labs into verilog/app.js (idempotent) and write labs.json.
usage: python3 inject.py <repo>"""
import json, os, re, sys, glob, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = sys.argv[1]
ORDER = ['soc-map', 'soc-ahb', 'soc-axi', 'soc-cap']
mods = []
for f in glob.glob(os.path.join(HERE, 'g_*.py')):
    spec = importlib.util.spec_from_file_location(os.path.basename(f)[:-3], f); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); mods.append(m)
mods.sort(key=lambda m: ORDER.index(m.G[0]))
NOTE = {
 'soc-map': "SoC basics from the SoC Architecture course: memory maps, address decoders and boot. Fix the design, run, get PASS. A ✓ marks the labs you have passed.",
 'soc-ahb': "AHB-Lite, UART and interrupts from SoC Architecture Ep. 2. Each lab has one thing broken: fix it, run, get PASS.",
 'soc-axi': "AXI from How AXI Actually Works: handshakes, bursts, strobes, IDs, arbitration and an AXI-Lite register block. Fix the design, run, get PASS.",
 'soc-cap': "Bring up a whole mini-SoC: three blocks have one bug each. The firmware prints PASS on the UART when they are all fixed.",
}
groups, labs, about, quiz, meta = [], [], {}, {}, []
for m in mods:
    gid, gtitle = m.G
    groups.append({'id': gid, 'title': gtitle, 'note': NOTE[gid]})
    for n, l in enumerate(m.LABS, 1):
        labs.append({'id': l['id'], 'group': gid, 'tag': f"{gtitle.split(':')[0]} · Lab {n}", 'title': l['title'], 'std': '2012',
                     'design': l['design'], 'tb': l['tb'], 'solution': {'design': l['sol']}})
        a = {'problem': l['problem'], 'tasks': l['tasks'], 'learn': l['learn']}
        if l.get('html'): a['html'] = l['html']
        about[l['id']] = a
        quiz[l['id']] = [{'type': 'choice', 'q': q['q'], 'options': q['options'], 'answer': q['answer'], 'explain': q['explain'], 'try': False} for q in l.get('quiz', [])]
        meta.append({'id': l['id'], 'title': l['title'], 'group': gtitle, 'gid': gid, 'n': n, 'tasks': l['tasks'], 'problem': l['problem']})
js = '/*SOC-BEGIN*/var SOCG=%s,SOCL=%s,SOCA=%s,SOCQ=%s;/*SOC-END*/' % tuple(json.dumps(x) for x in (groups, labs, about, quiz))
p = os.path.join(REPO, 'verilog/app.js'); s = open(p).read()
s = re.sub(r'/\*SOC-BEGIN\*/.*?/\*SOC-END\*/', '', s, flags=re.S)
anchor = 'var ee=document.body.dataset.lab;'
assert s.count(anchor) == 1
s = s.replace(anchor, js + anchor)
def once(old, new):
    global s
    if new in s: return
    assert s.count(old) == 1, old; s = s.replace(old, new)
once('var Mn=ee==="sva"||ee==="dv"||ee==="iq",', 'var Mn=ee==="sva"||ee==="dv"||ee==="iq"||ee==="soc",')
once('yn=t=>se?hn(t):hn(t)?!1:ee==="iq"?', 'yn=t=>se?hn(t):hn(t)?!1:ee==="soc"?t.startsWith("soc-"):t.startsWith("soc-")?!1:ee==="iq"?')
once('...on,...IQL];', '...on,...IQL,...SOCL];')
once('t.quiz=Je[t.id]||sn[t.id]||ln[t.id]||[];', 't.quiz=Je[t.id]||sn[t.id]||ln[t.id]||SOCQ[t.id]||[];')
once('...dn,...IQA}', '...dn,...IQA,...SOCA}')
once('...IQG,...an.map(', '...IQG,...SOCG,...an.map(')
once('vn=ee==="systemverilog"?', 'vn=ee==="soc"?"vdd-soclabs-v1":ee==="systemverilog"?')
once('textContent=i.length+(e.id==="examples"?" examples":" labs")', 'textContent=i.length+(e.id==="examples"?" examples":i.length===1?" lab":" labs")')
open(p, 'w').write(s)
json.dump(meta, open(os.path.join(HERE, 'labs.json'), 'w'), indent=1, ensure_ascii=False)
print(len(groups), 'groups', len(labs), 'labs')
