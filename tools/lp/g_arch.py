# Track C: architecture and PPA decisions. Each lab: edit a plan (config), the model evaluates it against goals.
TRACK = ("lp-arch", "Architecture & PPA", "Decide how many power domains, which voltages, which operating points and which power modes, and check the plan against power, area and timing goals.")

LABS = []

def table(rows, head):
    w = [max(len(str(r[i])) for r in [head] + rows) for i in range(len(head))]
    fmt = lambda r: "  ".join(str(c).ljust(w[i]) for i, c in enumerate(r)).rstrip()
    return "\n".join(["# " + fmt(head), "# " + "  ".join("-" * x for x in w)] + ["# " + fmt(r) for r in rows])

# ---------------------------------------------------------------------------------- a1 domains
A1 = dict(blocks={
  "cpu":    dict(leak=4.0, idle=0.60, area=26, ports=40, aon=False),
  "gpu":    dict(leak=6.0, idle=0.90, area=24, ports=30, aon=False),
  "dsp":    dict(leak=2.0, idle=0.65, area=10, ports=20, aon=False),
  "modem":  dict(leak=1.5, idle=0.80, area=8,  ports=16, aon=False),
  "periph": dict(leak=1.0, idle=0.20, area=24, ports=60, aon=False),
  "wakeup": dict(leak=0.2, idle=0.00, area=8,  ports=10, aon=True)},
  switchArea=0.04, domainFixed=0.5, isoArea=0.02, target=dict(saved=60, area=6.5, maxDomains=4))
A1_INFO = table([[k, v["leak"], f'{int(v["idle"]*100)}%', v["area"], v["ports"], "yes" if v["aon"] else ""] for k, v in A1["blocks"].items()],
                ["block", "leakage mW", "idle", "area %", "signals out", "must stay on"])
A1_START = """# Power domain plan. One [domain NAME] section per domain:
#   blocks     = the blocks in it
#   switchable = yes if it has a power switch (it is off only when ALL its blocks are idle)
#
""" + A1_INFO + """
#
# Cost of power gating: switch cells = 4% of the gated area, plus 0.5% fixed per switchable
# domain, plus 0.02% per isolated output signal.
# Goals: leakage saved >= 60%, gating area overhead <= 6.5%, at most 4 domains.

[domain PD_TOP]
blocks = cpu gpu dsp modem periph wakeup
switchable = no
"""
A1_SOL = A1_START.split("[domain PD_TOP]")[0] + """[domain PD_AON]
blocks = periph wakeup
switchable = no

[domain PD_GPU]
blocks = gpu
switchable = yes

[domain PD_CPU]
blocks = cpu dsp
switchable = yes

[domain PD_MODEM]
blocks = modem
switchable = yes
"""
LABS.append(dict(
  id="lp-a1", title="How many power domains?", diff="Medium",
  problem="Every switchable domain saves leakage while it is off, and costs area: power switches, isolation cells on every output, a control path. More domains is not automatically better, and blocks that idle at different times gain little from sharing a domain. Find a partition that meets the leakage goal within the area budget.",
  tasks=["Evaluate the starting plan: one always-on domain saves nothing.",
         "Split the blocks into at most 4 domains. Decide which ones get a power switch.",
         "Watch the area overhead: switching a busy block with many outputs costs more than it saves. Meet all three goals."],
  learn="Trade leakage savings against power-gating overhead when choosing power domains.",
  files={"plan.cfg": A1_START}, order=["plan.cfg"],
  solution={"plan.cfg": A1_SOL},
  actions=["ppa"], ppa=dict(model="domains", data=A1),
  quiz=[dict(q="Why is putting periph in a switchable domain a poor deal here?", options=["It has no leakage", "It is idle only 20% of the time and has 60 outputs to isolate: little saving, lots of overhead", "It must stay on", "It is too small"], answer=1, explain="Gating pays when a block leaks a lot and is idle a lot, relative to switch and isolation cost."),
        dict(q="cpu (idle 60%) and dsp (idle 65%) share a domain in the reference plan. When is that domain off?", options=["60% of the time", "Only when both are idle; the model assumes their idle times overlap, so at most 60%", "65%", "Always"], answer=1, explain="A shared domain can only switch off when every block in it is idle. Group blocks whose idle periods coincide.")],
))

# ---------------------------------------------------------------------------------- a2 voltages
A2 = dict(blocks={
  "cpu":    dict(domain="PD_CPU", path=1.05, f=800, alphaC=0.05),
  "gpu":    dict(domain="PD_GPU", path=1.50, f=500, alphaC=0.08),
  "dsp":    dict(domain="PD_DSP", path=2.00, f=400, alphaC=0.03),
  "periph": dict(domain="PD_AON", path=3.00, f=200, alphaC=0.02)},
  levels=[0.7, 0.8, 0.9, 1.0],
  links=[["PD_CPU", "PD_GPU", 64], ["PD_CPU", "PD_DSP", 32], ["PD_CPU", "PD_AON", 40], ["PD_GPU", "PD_AON", 30], ["PD_DSP", "PD_AON", 30], ["PD_GPU", "PD_DSP", 16]],
  lsPower=0.05, target=76)
A2_INFO = table([[k, v["domain"], v["path"], v["f"], f'{1000 / v["f"]:.2f}'] for k, v in A2["blocks"].items()], ["block", "domain", "critical path at 1.0 V (ns)", "clock MHz", "period ns"])
A2_START = """# Supply voltage per power domain. Library corners: 0.7, 0.8, 0.9, 1.0 V.
# Lower voltage: dynamic power ~ V^2, but gates get slower (0.9 V: x1.10, 0.8 V: x1.24, 0.7 V: x1.45).
#
""" + A2_INFO + """
#
# Signals between domains at different voltages need level shifters (0.05 mW each):
#   CPU-GPU 64, CPU-DSP 32, CPU-AON 40, GPU-AON 30, DSP-AON 30, GPU-DSP 16
# Goals: every block meets its clock, total power <= 76 mW.

[domain PD_CPU]
voltage = 1.0
[domain PD_GPU]
voltage = 1.0
[domain PD_DSP]
voltage = 1.0
[domain PD_AON]
voltage = 1.0
"""
A2_SOL = A2_START.split("[domain PD_CPU]")[0] + """[domain PD_CPU]
voltage = 0.9
[domain PD_GPU]
voltage = 0.8
[domain PD_DSP]
voltage = 0.8
[domain PD_AON]
voltage = 0.8
"""
LABS.append(dict(
  id="lp-a2", title="Pick a voltage per domain", diff="Medium",
  problem="Each power domain can run at its own voltage. Dynamic power falls with V squared, so every domain should run as low as its timing allows. But every signal between two domains at different voltages needs a level shifter, which costs power and delay. Find the voltages that meet every clock at the lowest total power.",
  tasks=["Evaluate the plan: everything at 1.0 V meets timing but burns too much.",
         "Lower each domain to the lowest corner where its block still meets its clock period.",
         "Count the level shifters. If you are close, check whether running one domain a step higher removes enough shifters to pay for itself."],
  learn="Multi-voltage planning: timing slack, V squared, and the hidden cost of level shifters.",
  files={"plan.cfg": A2_START}, order=["plan.cfg"],
  solution={"plan.cfg": A2_SOL},
  actions=["ppa"], ppa=dict(model="voltages", data=A2),
  quiz=[dict(q="periph meets timing at 0.7 V. Why does the reference plan run PD_AON at 0.8 V?", options=["Timing", "At 0.8 V it matches GPU and DSP, which removes 60 level shifters; that saves more than the extra V^2 power of a small block", "Leakage", "0.7 V is not allowed"], answer=1, explain="The lowest voltage per block is not the lowest power for the chip when domain crossings are many."),
        dict(q="Dropping from 1.0 V to 0.8 V cuts dynamic power by about", options=["20%", "36%", "50%", "64%"], answer=1, explain="P ~ V^2: 0.8^2 = 0.64, a 36% saving at the same frequency.")],
))

# ---------------------------------------------------------------------------------- a3 dvfs
A3 = dict(fmaxAt1V=1000, phases=[
  dict(name="video", cycles=20, window=40), dict(name="ui", cycles=6, window=10),
  dict(name="boost", cycles=9, window=10), dict(name="idle", cycles=0.5, window=50)],
  ceff=0.01, leak=0.02, maxOpps=3, target=1.1)
A3_START = """# DVFS: define operating points (voltage + frequency) and pick one per workload phase.
# Max frequency is 1000 MHz at 1.0 V and drops with voltage (0.9 V: 909, 0.8 V: 807, 0.7 V: 690 MHz).
# Energy = switching (~ V^2 per cycle) + leakage (~ V^3 for the whole window: the domain stays on).
#
#   phase   work (Mcycles)  must finish within (ms)
#   video   20              40
#   ui      6               10
#   boost   9               10
#   idle    0.5             50
#
# Goals: every phase finishes in its window, total energy <= 1.1 mJ, at most 3 operating points.

[opp nominal]
voltage = 1.0
freq = 1000

[phases]
video = nominal
ui = nominal
boost = nominal
idle = nominal
"""
A3_SOL = A3_START.split("[opp nominal]")[0] + """[opp low]
voltage = 0.7
freq = 690

[opp mid]
voltage = 0.9
freq = 909

[phases]
video = low
ui = low
boost = mid
idle = low
"""
LABS.append(dict(
  id="lp-a3", title="DVFS operating points", diff="Medium",
  problem="A fixed 1.0 V supply is sized for the heaviest phase and wastes energy everywhere else. With dynamic voltage and frequency scaling you choose a few operating points, and run each phase at the lowest one that still finishes in time.",
  tasks=["Evaluate the single operating point: on time, but too much energy.",
         "Define up to 3 operating points. Run each at the highest frequency its voltage allows.",
         "Map each phase to the lowest point that finishes in its window, until energy is under the goal."],
  learn="DVFS: operating points, deadlines, and why lower voltage beats racing to idle when the domain cannot be switched off.",
  files={"dvfs.cfg": A3_START}, order=["dvfs.cfg"],
  solution={"dvfs.cfg": A3_SOL},
  actions=["ppa"], ppa=dict(model="dvfs", data=A3),
  quiz=[dict(q="Why is 0.7 V at 400 MHz worse than 0.7 V at 690 MHz for the video phase here?", options=["Same energy", "400 MHz takes 50 ms and misses the 40 ms window; at a given voltage, run as fast as it allows", "It uses more leakage", "It is better"], answer=1, explain="At fixed voltage the energy per cycle is the same; a lower clock only adds risk to the deadline (and leakage time if the domain could be switched off)."),
        dict(q="When would 'race to idle' (run fast at high V, then switch off) beat DVFS?", options=["Never", "When the domain can be power-gated after finishing, and leakage dominates", "Always", "Only at 1.0 V"], answer=1, explain="If the idle time can be gated, finishing early cuts leakage time to near zero. Here the domain stays on for the whole window, so lower voltage wins.")],
))

# ---------------------------------------------------------------------------------- a4 gating break-even
A4 = dict(leak=5, leakOff=0.2, cost=120, wake=10, idles=[
  dict(us=2, n=5000, maxWake=1), dict(us=15, n=800, maxWake=5), dict(us=40, n=300, maxWake=20),
  dict(us=200, n=100, maxWake=50), dict(us=5000, n=10, maxWake=1000)], target=180000)
A4_START = """# Power-gating policy: gate the domain only when an idle period is longer than a threshold.
# Leakage: 5 nJ/us powered, 0.2 nJ/us gated. Each gate + wake-up cycle costs 120 nJ
# (charging the rail, save/restore, PMU sequence) and takes 10 us.
#
#   idle length (us)   count   must be awake again within (us)
#   2                  5000    1
#   15                 800     5
#   40                 300     20
#   200                100     50
#   5000               10      1000
#
# Goals: idle energy <= 180000 nJ, never gate an idle period whose wake-up deadline is shorter than 10 us.

[policy]
gate_if_idle_us = 1
"""
LABS.append(dict(
  id="lp-a4", title="Power-gating break-even", diff="Easy",
  problem="Switching a domain off is not free: the rail must be recharged, state saved and restored, and the wake-up takes time. Gating a short idle period costs more energy than it saves, and may wake up too late. Find the threshold that gates only the idle periods worth it.",
  tasks=["Evaluate the policy that gates every idle period: energy explodes and deadlines are missed.",
         "Work out the break-even idle time: overhead / (leakage on - leakage off).",
         "Set the threshold so that energy meets the goal and no gated period misses its wake-up deadline."],
  learn="Break-even time for power gating, and wake-up latency as a second constraint.",
  files={"policy.cfg": A4_START}, order=["policy.cfg"],
  solution={"policy.cfg": A4_START.replace("gate_if_idle_us = 1", "gate_if_idle_us = 25")},
  actions=["ppa"], ppa=dict(model="gating", data=A4),
  quiz=[dict(q="What is the break-even idle time here?", options=["10 us", "About 25 us", "120 us", "2 us"], answer=1, explain="120 nJ / (5 - 0.2) nJ/us = 25 us. Shorter idle periods cost more to gate than they save."),
        dict(q="The 15 us periods would be close to break-even anyway. What rules them out completely?", options=["Nothing", "Their 5 us wake-up deadline is shorter than the 10 us wake-up time", "They are too many", "Leakage"], answer=1, explain="Latency is a hard constraint, energy is a trade-off. Check both.")],
))

# ---------------------------------------------------------------------------------- a5 inrush
A5 = dict(total=48, peakAll=600, settle=40, maxPeak=120, maxWake=400)
A5_START = """# Power switch turn-on. 48 switch cells charge the domain's rail.
# All at once: 600 mA peak in-rush, which droops the always-on supply next door.
# Split them into equal groups turned on one after another (daisy chain).
# A group needs 40 ns to charge its share; starting the next one earlier overlaps their currents.
# Goals: peak in-rush <= 120 mA, wake-up time <= 400 ns.

[switches]
groups = 1
stagger_ns = 0
"""
LABS.append(dict(
  id="lp-a5", title="Switch in-rush vs wake-up time", diff="Easy",
  problem="When a power switch closes, the whole domain's capacitance charges at once. The in-rush current droops the supply of the neighbours that are still running, and can corrupt them. Switches are turned on in a chain of groups to spread the current, but every group adds wake-up time.",
  tasks=["Evaluate: one group gives a huge current spike.",
         "Choose a number of groups (48 must split evenly) and a delay between them.",
         "Meet both the peak-current and the wake-up goals."],
  learn="Daisy-chained power switches: the trade-off between in-rush current and wake-up latency.",
  files={"switches.cfg": A5_START}, order=["switches.cfg"],
  solution={"switches.cfg": A5_START.replace("groups = 1\nstagger_ns = 0", "groups = 6\nstagger_ns = 40")},
  actions=["ppa"], ppa=dict(model="inrush", data=A5),
  quiz=[dict(q="What usually sets the stagger between switch groups in a real design?", options=["The clock", "The delay of the buffer chain that passes the enable from group to group (an acknowledge comes out of the end)", "The PST", "Isolation"], answer=1, explain="Switch cells are often chained: each passes its enable on through a buffer. The ack at the end tells the PMU the rail is up."),
        dict(q="Why do many designs use 'weak' switches first, then 'strong' ones?", options=["Cheaper", "A few high-resistance switches charge the rail slowly with little current; the low-resistance ones close once the rail is nearly up", "For isolation", "For retention"], answer=1, explain="Two-stage (trickle then hammer) switching keeps the peak low without a long chain of equal groups.")],
))

# ---------------------------------------------------------------------------------- a6 sram
A6 = dict(modes={
  "active_idle": dict(leak=10, cost=0, wake=0, keeps=True),
  "light_sleep": dict(leak=4, cost=5, wake=0.05, keeps=True),
  "deep_sleep":  dict(leak=1.5, cost=40, wake=1, keeps=True),
  "shutdown":    dict(leak=0.1, cost=300, wake=5, keeps=False)},
  idles=[dict(name="short", us=3, n=2000, maxWake=0.1, keep=True), dict(name="frame", us=200, n=300, maxWake=2, keep=True),
         dict(name="standby", us=20000, n=5, maxWake=50, keep=False), dict(name="between", us=50, n=400, maxWake=0.5, keep=True)],
  target=240000)
A6_START = """# SRAM low-power modes. Pick one mode per kind of idle period.
#
#   mode         leakage nJ/us  enter+exit nJ  wake-up us  keeps data
#   active_idle  10             0              0           yes
#   light_sleep  4              5              0.05        yes   (periphery off)
#   deep_sleep   1.5            40             1           yes   (array at retention voltage)
#   shutdown     0.1            300            5           no    (array off)
#
#   idle period  length us  count  wake-up within us  data needed after
#   short        3          2000   0.1                yes
#   frame        200        300    2                  yes
#   standby      20000      5      50                 no
#   between      50         400    0.5                yes
#
# Goals: no deadline missed, no needed data lost, energy <= 240000 nJ.

[policy]
short   = active_idle
frame   = active_idle
standby = active_idle
between = active_idle
"""
A6_SOL = A6_START.split("[policy]")[0] + """[policy]
short   = light_sleep
frame   = deep_sleep
standby = shutdown
between = light_sleep
"""
LABS.append(dict(
  id="lp-a6", title="Memory low-power modes", diff="Medium",
  problem="Memories are often the largest share of leakage. Most SRAM macros offer several low-power modes: deeper ones leak less but cost more to enter and leave, wake up slower, and the deepest loses the contents. Pick the mode for each kind of idle period.",
  tasks=["Evaluate: leaving the memory active in every idle period burns far too much.",
         "For each idle period, find the deepest mode that keeps the data if needed and wakes up in time.",
         "Then check it pays: a deeper mode's entry cost must be recovered within the idle period."],
  learn="Light sleep, deep sleep (retention) and shutdown in SRAMs, and choosing between them with latency, data and energy constraints.",
  files={"memory.cfg": A6_START}, order=["memory.cfg"],
  solution={"memory.cfg": A6_SOL},
  actions=["ppa"], ppa=dict(model="sram", data=A6),
  quiz=[dict(q="Why not deep_sleep for the 'between' periods?", options=["Energy", "Its 1 us wake-up misses the 0.5 us deadline", "It loses data", "It is not allowed"], answer=1, explain="Wake-up latency limits how deep you can go, whatever the energy says."),
        dict(q="What does deep_sleep (retention mode) do physically?", options=["Turns the array off", "Lowers the array supply to just above the voltage where the bit cells still hold data, and switches the periphery off", "Stops the clock only", "Writes the data to flash"], answer=1, explain="Retention voltage keeps the cross-coupled inverters stable at minimum leakage; reads and writes need the full voltage back.")],
))

# ---------------------------------------------------------------------------------- a7 peak power
A7 = dict(jobs=12, engines=4, pEngine=300, jobMs=2, base=100, window=12, maxPeak=800, maxAvg=720)
A7_START = """# Peak vs average power. 12 equal jobs run on 4 accelerator engines.
# Each engine draws 300 mW at full clock and needs 2 ms per job; the rest of the chip draws 100 mW.
# The batch must finish in a 12 ms window. The power grid and package allow 800 mW peak.
#   max_concurrent = engines running at once (1..4)
#   throttle       = clock fraction for the engines (0 < throttle <= 1): power and speed scale together
# Goals: peak <= 800 mW, average over the window <= 720 mW, done within 12 ms.

[schedule]
max_concurrent = 4
throttle = 1.0
"""
LABS.append(dict(
  id="lp-a7", title="Peak power and IR drop", diff="Easy",
  problem="Average power decides battery life and heat; peak power decides IR drop, the package and the regulator. Starting every engine at once finishes fastest but may draw more current than the power grid can deliver without the supply sagging. Schedule the work to stay under the peak limit and still finish in time.",
  tasks=["Evaluate: four engines at full clock exceed the peak limit.",
         "Limit concurrency, throttle the clock, or both.",
         "Meet the peak, the average and the deadline goals together."],
  learn="Peak vs average power, and power capping by scheduling and throttling.",
  files={"schedule.cfg": A7_START}, order=["schedule.cfg"],
  solution={"schedule.cfg": A7_START.replace("max_concurrent = 4\nthrottle = 1.0", "max_concurrent = 2\nthrottle = 1.0")},
  actions=["ppa"], ppa=dict(model="peak", data=A7),
  quiz=[dict(q="Why does finishing later not change the energy of the jobs themselves in this model?", options=["It does", "Each job needs the same number of cycles; at a fixed voltage the energy per cycle is the same, only the 100 mW background burns longer", "Throttling saves energy", "Engines leak more"], answer=1, explain="Throttling the clock without lowering voltage spreads the same switching energy over more time: lower power, same energy (plus background)."),
        dict(q="What happens in silicon when peak current exceeds what the grid can deliver?", options=["Nothing", "The supply droops (IR drop and L di/dt), gates slow down and timing can fail", "Leakage rises", "Isolation turns on"], answer=1, explain="Dynamic voltage droop is why big chips add current limiters, staggered starts and on-die decoupling.")],
))
