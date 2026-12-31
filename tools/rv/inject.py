"""Inject the RISC-V labs into verilog/app.js (idempotent, run AFTER tools/soc/inject.py) and write labs.json.
usage: python3 inject.py <repo>"""
import json, os, re, sys, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = sys.argv[1]
sys.path.insert(0, HERE)
ORDER = ['g_isa', 'g_asm', 'g_sc', 'g_mp', 'g_ver', 'g_rtl', 'g_hdl']
NOTE = {
 'rv-isa': "From the RISC-V course, Part 1 and 2: instruction fields, immediates, the ALU, the register file, branches and byte loads. Each lab has something broken: fix it, run, get PASS.",
 'rv-asm': "Assembly programs, Part 2: write the loops yourself with a tiny assembler built from Verilog tasks. The program then runs on a real RISC-V core.",
 'rv-sc': "The single-cycle processor, Part 2: control tables, the ALU decoder, adding instructions and function calls.",
 'rv-mp': "Multicycle and pipelined processors, Part 3: the FSM controller, forwarding, load-use stalls and flushes.",
 'rv-hdl': "RTL writing, from the Harris and Harris HDL companion topics: fix and write combinational blocks, flops, FSMs, counters, memories and a register file in Verilog.",
 'rv-rtl': "Write the CPU yourself: each lab gives an empty module and a testbench. Write the field splitter, immediate generator, ALU, register file, decoders, load/store unit, forwarding and hazard logic, and wire up the single-cycle core.",
 'rv-ver': "Verification, Part 4: scoreboard, coverage, constrained-random stimulus and a debug capstone.",
}
groups, labs, about, quiz, meta = [], [], {}, {}, []
for name in ORDER:
    m = importlib.import_module(name)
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
js = '/*RV-BEGIN*/var RVG=%s,RVL=%s,RVA=%s,RVQ=%s;/*RV-END*/' % tuple(json.dumps(x) for x in (groups, labs, about, quiz))
p = os.path.join(REPO, 'verilog/app.js'); s = open(p).read()
s = re.sub(r'/\*RV-BEGIN\*/.*?/\*RV-END\*/', '', s, flags=re.S)
anchor = '/*SOC-BEGIN*/'
assert s.count(anchor) == 1, 'run tools/soc/inject.py first'
s = s.replace(anchor, js + anchor)
def once(old, new):
    global s
    if new in s: return
    assert s.count(old) == 1, old; s = s.replace(old, new)
once('||ee==="iq"||ee==="soc",', '||ee==="iq"||ee==="soc"||ee==="rv",')
once('ee==="soc"?t.startsWith("soc-"):t.startsWith("soc-")?!1:ee==="iq"?', 'ee==="soc"?t.startsWith("soc-"):ee==="rv"?t.startsWith("rv-"):t.startsWith("soc-")||t.startsWith("rv-")?!1:ee==="iq"?')
once('...IQL,...SOCL];', '...IQL,...SOCL,...RVL];')
once('||SOCQ[t.id]||[];', '||SOCQ[t.id]||RVQ[t.id]||[];')
once('...IQA,...SOCA}', '...IQA,...SOCA,...RVA}')
once('...IQG,...SOCG,...an.map(', '...IQG,...SOCG,...RVG,...an.map(')
once('vn=ee==="soc"?"vdd-soclabs-v1":', 'vn=ee==="rv"?"vdd-rvlabs-v1":ee==="soc"?"vdd-soclabs-v1":')
open(p, 'w').write(s)
json.dump(meta, open(os.path.join(HERE, 'labs.json'), 'w'), indent=1, ensure_ascii=False)
print(len(groups), 'groups', len(labs), 'labs')
