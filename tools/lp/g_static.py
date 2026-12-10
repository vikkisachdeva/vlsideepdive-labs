# Track A: static low-power checks. Each lab: starter fails the LP check, solution passes.
TRACK = ("lp-static", "Static checks", "Read and fix power intent with the static low-power checker: isolation, clamp values, level shifters, control signals, retention, power states and the netlist.")

# ---------------------------------------------------------------------------------- shared RTL
CPU = """// CPU core (switchable power domain PD_CPU)
module cpu (input  wire       clk, input wire rst_n,
            output reg  [3:0] cnt,
            output wire       irq);        // one-cycle interrupt when cnt wraps
  always @(posedge clk or negedge rst_n)
    if (!rst_n) cnt <= 0; else cnt <= cnt + 1;
  assign irq = (cnt == 4'd15);
endmodule
"""
PMU = """// Power management unit (always on): puts PD_CPU to sleep when 'sleep' is high
module pmu (input  wire clk, input wire rst_n, input wire sleep,
            output reg  cpu_pwr_en,      // power switch control: 1 = PD_CPU powered
            output reg  cpu_iso);        // isolation enable: 1 = clamp PD_CPU outputs
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin cpu_pwr_en <= 1; cpu_iso <= 0; end
    else if (sleep) begin cpu_iso <= 1; if (cpu_iso) cpu_pwr_en <= 0; end     // isolate first, then power off
    else begin cpu_pwr_en <= 1; if (cpu_pwr_en) cpu_iso <= 0; end             // power on first, then release
endmodule
"""
IRQC = """// Interrupt controller (always on): counts interrupts from the CPU
module irq_ctrl (input  wire       clk, input wire rst_n,
                 input  wire       irq,     // lp: off_value=0   (no interrupt while the CPU sleeps)
                 output reg  [7:0] count);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) count <= 0; else count <= count + irq;
endmodule
"""
TOP1 = """module top (input wire clk, input wire rst_n, input wire sleep, output wire [7:0] irq_count);
  wire [3:0] cnt;
  wire       irq, cpu_pwr_en, cpu_iso;
  pmu      u_pmu (.clk(clk), .rst_n(rst_n), .sleep(sleep), .cpu_pwr_en(cpu_pwr_en), .cpu_iso(cpu_iso));
  cpu      u_cpu (.clk(clk), .rst_n(rst_n), .cnt(cnt), .irq(irq));
  irq_ctrl u_irq (.clk(clk), .rst_n(rst_n), .irq(irq), .count(irq_count));
endmodule
"""
DESIGN1 = CPU + "\n" + PMU + "\n" + IRQC + "\n" + TOP1

UPF_DOMAINS = """# ---- power domains ----
create_power_domain PD_TOP -include_scope
create_power_domain PD_CPU -elements {u_cpu}

# ---- supplies ----
create_supply_net VDD
create_supply_net VDD_CPU
set_domain_supply_net PD_TOP -primary_power_net VDD     -primary_ground_net VSS
set_domain_supply_net PD_CPU -primary_power_net VDD_CPU -primary_ground_net VSS

# ---- power switch: VDD -> VDD_CPU, on when cpu_pwr_en = 1 ----
create_power_switch SW_CPU -domain PD_CPU \\
  -input_supply_port  {in VDD} \\
  -output_supply_port {out VDD_CPU} \\
  -control_port       {en cpu_pwr_en} \\
  -on_state           {on in {en}}
"""
UPF_PST = """
# ---- power states ----
add_port_state VDD     -state {ON 1.0}
add_port_state VDD_CPU -state {ON 1.0} -state {OFF off}
create_pst chip -supplies {VDD VDD_CPU}
add_pst_state RUN   -pst chip -state {ON ON}
add_pst_state SLEEP -pst chip -state {ON OFF}
"""
ISO_OK = """
# ---- isolation: clamp PD_CPU outputs while it is off ----
set_isolation ISO_CPU -domain PD_CPU -applies_to outputs \\
  -clamp_value 0 -isolation_power_net VDD -location parent
set_isolation_control ISO_CPU -domain PD_CPU \\
  -isolation_signal cpu_iso -isolation_sense high
"""

LABS = []

# ---------------------------------------------------------------------------------- s1
S1_UPF = UPF_DOMAINS.replace("set_domain_supply_net PD_CPU -primary_power_net VDD_CPU -primary_ground_net VSS\n", "") + UPF_PST + ISO_OK
LABS.append(dict(
  id="lp-s1", title="Read the power intent", diff="Easy",
  problem="Every low-power flow starts from the power intent: which blocks sit in which power domain, which supply powers each domain, which supplies can be switched off, and which combinations of on and off are legal. A UPF file says all of this. Before you can check anything, you have to read it fluently.",
  tasks=["Read design.v and design.upf: find the two domains, their supplies and the power switch.",
         "Run the LP check: one domain has no primary supply, so the checker cannot tell when it is on.",
         "Add the missing set_domain_supply_net line and run until the check is clean. Then answer the quiz from the report."],
  learn="Read create_power_domain, set_domain_supply_net, create_power_switch and the power state table (PST), and draw the domain map of a design.",
  files={"design.v": DESIGN1, "design.upf": S1_UPF}, order=["design.upf", "design.v"],
  solution={"design.upf": UPF_DOMAINS + UPF_PST + ISO_OK},
  actions=["check"],
  quiz=[dict(q="Which supply powers PD_CPU?", options=["VDD", "VDD_CPU, which the switch SW_CPU makes from VDD", "VSS", "cpu_pwr_en"], answer=1, explain="set_domain_supply_net PD_CPU -primary_power_net VDD_CPU. VDD_CPU is the output of the power switch SW_CPU, whose input is VDD."),
        dict(q="In which power state is PD_CPU off?", options=["RUN", "SLEEP", "Both", "Neither"], answer=1, explain="The PST row SLEEP has VDD ON and VDD_CPU OFF: the CPU is off, the always-on logic in PD_TOP keeps running."),
        dict(q="What turns the CPU's power switch on?", options=["sleep = 1", "cpu_pwr_en = 1", "cpu_iso = 1", "rst_n = 0"], answer=1, explain="-control_port {en cpu_pwr_en} -on_state {on in {en}}: the switch conducts when en (the net cpu_pwr_en) is 1.")],
))

# ---------------------------------------------------------------------------------- s2
LABS.append(dict(
  id="lp-s2", title="Missing isolation", diff="Easy",
  problem="When a power domain is switched off, its outputs float to unknown values. Any always-on block that reads them can see a glitch or a false interrupt. Every signal that leaves a switchable domain and enters a domain that stays on needs an isolation cell that clamps it to a safe value.",
  tasks=["Run the LP check and read the ISO_MISSING error: which signal crosses from PD_CPU to PD_TOP?",
         "Add an isolation strategy for PD_CPU's outputs with set_isolation and set_isolation_control (the PMU already drives cpu_iso).",
         "Pick the clamp value the interrupt controller needs and run until the check is clean."],
  learn="Find signals that need isolation, and write set_isolation and set_isolation_control.",
  files={"design.v": DESIGN1, "design.upf": UPF_DOMAINS + UPF_PST + "\n# TODO: isolate the outputs of PD_CPU while it is off\n"}, order=["design.upf", "design.v"],
  solution={"design.upf": UPF_DOMAINS + UPF_PST + ISO_OK},
  actions=["check"],
  quiz=[dict(q="Why does irq need isolation but clk does not?", options=["clk is faster", "irq goes from the switchable PD_CPU into always-on PD_TOP; clk goes from PD_TOP into PD_CPU", "clk has no reset", "irq is one bit"], answer=1, explain="Isolation is needed where a domain that can be OFF drives a domain that is ON. clk is driven by the always-on side, so it is never undriven."),
        dict(q="What would the interrupt controller see without isolation while the CPU sleeps?", options=["0", "1", "An unknown, floating value that may count as interrupts", "The last value before power-off"], answer=2, explain="An unpowered output floats. In simulation it is X; in silicon it can drift and toggle, giving false interrupts and extra current.")],
))

# ---------------------------------------------------------------------------------- s3
CPU3 = """// CPU core (switchable power domain PD_CPU)
module cpu (input  wire       clk, input wire rst_n,
            output reg  [3:0] cnt,
            output wire       irq,         // active-high interrupt
            output wire       bus_req_n);  // active-low bus request
  always @(posedge clk or negedge rst_n)
    if (!rst_n) cnt <= 0; else cnt <= cnt + 1;
  assign irq       = (cnt == 4'd15);
  assign bus_req_n = !(cnt[1:0] == 2'd3);
endmodule
"""
BUS3 = """// Bus arbiter (always on): grants the bus when bus_req_n is low
module arbiter (input  wire clk, input wire rst_n,
                input  wire bus_req_n,     // lp: off_value=1   (a sleeping CPU must not request the bus)
                output reg  grant);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) grant <= 0; else grant <= !bus_req_n;
endmodule
"""
TOP3 = """module top (input wire clk, input wire rst_n, input wire sleep, output wire [7:0] irq_count, output wire grant);
  wire [3:0] cnt;
  wire       irq, bus_req_n, cpu_pwr_en, cpu_iso;
  pmu      u_pmu (.clk(clk), .rst_n(rst_n), .sleep(sleep), .cpu_pwr_en(cpu_pwr_en), .cpu_iso(cpu_iso));
  cpu      u_cpu (.clk(clk), .rst_n(rst_n), .cnt(cnt), .irq(irq), .bus_req_n(bus_req_n));
  irq_ctrl u_irq (.clk(clk), .rst_n(rst_n), .irq(irq), .count(irq_count));
  arbiter  u_arb (.clk(clk), .rst_n(rst_n), .bus_req_n(bus_req_n), .grant(grant));
endmodule
"""
DESIGN3 = CPU3 + "\n" + PMU + "\n" + IRQC + "\n" + BUS3 + "\n" + TOP3
ISO3_BAD = """
# ---- isolation ----
set_isolation ISO_CPU -domain PD_CPU -applies_to outputs \\
  -clamp_value 0 -isolation_power_net VDD -location parent
set_isolation_control ISO_CPU -domain PD_CPU \\
  -isolation_signal cpu_iso -isolation_sense high
"""
ISO3_OK = """
# ---- isolation: active-high signals clamp to 0, active-low signals clamp to 1 ----
set_isolation ISO_LO -domain PD_CPU -applies_to outputs -elements {u_cpu/irq} \\
  -clamp_value 0 -isolation_power_net VDD -location parent
set_isolation_control ISO_LO -domain PD_CPU -isolation_signal cpu_iso -isolation_sense high

set_isolation ISO_HI -domain PD_CPU -applies_to outputs -elements {u_cpu/bus_req_n} \\
  -clamp_value 1 -isolation_power_net VDD -location parent
set_isolation_control ISO_HI -domain PD_CPU -isolation_signal cpu_iso -isolation_sense high
"""
LABS.append(dict(
  id="lp-s3", title="Wrong clamp value", diff="Easy",
  problem="Isolation is only safe if it clamps each signal to the value that means 'nothing happening' for the receiver. For an active-high interrupt that is 0. For an active-low request or reset it is 1: clamping it to 0 means 'request', which is worse than no isolation at all.",
  tasks=["Run the LP check and read ISO_CLAMP: which receiver needs a different clamp?",
         "Split the single strategy into two with -elements: irq clamps to 0, bus_req_n clamps to 1.",
         "Run until the check is clean."],
  learn="Choose the clamp value from the receiver's point of view, and target strategies at signals with -elements.",
  files={"design.v": DESIGN3, "design.upf": UPF_DOMAINS + UPF_PST + ISO3_BAD}, order=["design.upf", "design.v"],
  solution={"design.upf": UPF_DOMAINS + UPF_PST + ISO3_OK},
  actions=["check"],
  quiz=[dict(q="What happens in silicon if bus_req_n is clamped to 0 while the CPU sleeps?", options=["Nothing", "The arbiter sees a permanent bus request and grants the bus to a sleeping CPU", "The CPU wakes up", "The clamp cell burns"], answer=1, explain="0 on an active-low request means 'I want the bus'. The arbiter would grant the bus to a CPU that is off, blocking every other master."),
        dict(q="Who decides the clamp value?", options=["The sender's last value", "The receiver: the value that means inactive to it", "Always 0", "The synthesis tool"], answer=1, explain="The clamp must look like 'idle' to the block that keeps running, so it follows the receiver's polarity.")],
))

# ---------------------------------------------------------------------------------- s4
UPF4 = """# ---- power domains: the CPU runs at a lower voltage to save power ----
create_power_domain PD_TOP -include_scope
create_power_domain PD_CPU -elements {u_cpu}
create_supply_net VDD
create_supply_net VDD_LOW
set_domain_supply_net PD_TOP -primary_power_net VDD     -primary_ground_net VSS
set_domain_supply_net PD_CPU -primary_power_net VDD_LOW -primary_ground_net VSS

# ---- power states: both always on, at different voltages ----
add_port_state VDD     -state {HV 1.0}
add_port_state VDD_LOW -state {LV 0.8}
create_pst chip -supplies {VDD VDD_LOW}
add_pst_state RUN -pst chip -state {HV LV}
"""
LS4_OK = """
# ---- level shifters: 0.8 V outputs of PD_CPU must be raised to 1.0 V ----
set_level_shifter LS_CPU -domain PD_CPU -applies_to outputs -rule low_to_high -location parent
"""
CPU4 = """// CPU core at 0.8 V (PD_CPU); gets its start command from the always-on controller
module cpu (input  wire       clk, input wire rst_n, input wire start,
            output reg  [3:0] cnt,
            output wire       irq);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) cnt <= 0; else if (start) cnt <= cnt + 1;
  assign irq = (cnt == 4'd15);
endmodule
"""
TOP4 = """// always-on controller at 1.0 V
module ctrl (input wire clk, input wire rst_n, output reg start);
  always @(posedge clk or negedge rst_n) if (!rst_n) start <= 0; else start <= 1;
endmodule

module top (input wire clk, input wire rst_n, output wire [7:0] irq_count);
  wire [3:0] cnt;
  wire       irq, start;
  ctrl     u_ctl (.clk(clk), .rst_n(rst_n), .start(start));
  cpu      u_cpu (.clk(clk), .rst_n(rst_n), .start(start), .cnt(cnt), .irq(irq));
  irq_ctrl u_irq (.clk(clk), .rst_n(rst_n), .irq(irq), .count(irq_count));
endmodule
"""
LABS.append(dict(
  id="lp-s4", title="Level shifters", diff="Easy",
  problem="A domain at 0.8 V drives a domain at 1.0 V. Its 'high' is 0.8 V, which the 1.0 V receiver may read as somewhere in between: the input transistors stay partly on, leak, and may switch late. Signals going from low to high voltage need a level shifter. The other direction is often fine.",
  tasks=["Run the LP check: which crossing is an error and which is only information?",
         "Add a level-shifter strategy for the direction that needs it.",
         "Run until the check is clean, then answer the quiz."],
  learn="Find where level shifters are required, and write set_level_shifter with the right -rule.",
  files={"design.v": CPU4 + "\n" + IRQC + "\n" + TOP4, "design.upf": UPF4 + "\n# TODO: add the level shifters this design needs\n"}, order=["design.upf", "design.v"],
  solution={"design.upf": UPF4 + LS4_OK},
  actions=["check"],
  quiz=[dict(q="Which direction needs the level shifter here?", options=["1.0 V -> 0.8 V (start)", "0.8 V -> 1.0 V (irq, cnt)", "Both", "Neither: both are always on"], answer=1, explain="Low to high: a 0.8 V high does not fully turn off the 1.0 V receiver's PMOS. High to low (start) is tolerated by this library's receivers, so the checker only reports it as information."),
        dict(q="Why is a 1.0 V -> 0.8 V crossing usually acceptable?", options=["It is never acceptable", "A 1.0 V high is above the 0.8 V receiver's switching threshold, so it reads clean 0s and 1s (as long as the input stage tolerates it)", "Because it is slower", "Because isolation covers it"], answer=1, explain="The receiver sees full logic levels. Some libraries still require high_to_low shifters to protect thin-oxide inputs, which is why it is a library rule, not physics.")],
))

# ---------------------------------------------------------------------------------- s5
CPU5 = """// CPU core (switchable PD_CPU). It also has two outputs that ask for sleep.
module cpu (input  wire       clk, input wire rst_n, input wire sleep,
            output reg  [3:0] cnt,
            output wire       irq,
            output reg        iso_req,     // CPU-side copy of 'isolate me'
            output reg        pwr_req);    // CPU-side copy of 'keep me powered'
  always @(posedge clk or negedge rst_n)
    if (!rst_n) cnt <= 0; else cnt <= cnt + 1;
  assign irq = (cnt == 4'd15);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin iso_req <= 0; pwr_req <= 1; end
    else begin iso_req <= sleep; pwr_req <= !sleep; end
endmodule
"""
TOP5_BAD = """module top (input wire clk, input wire rst_n, input wire sleep, output wire [7:0] irq_count);
  wire [3:0] cnt;
  wire       irq, cpu_pwr_en, cpu_iso;
  // The CPU drives its own power switch and isolation enable.
  pmu      u_pmu (.clk(clk), .rst_n(rst_n), .sleep(sleep), .cpu_pwr_en(), .cpu_iso());
  cpu      u_cpu (.clk(clk), .rst_n(rst_n), .sleep(sleep), .cnt(cnt), .irq(irq), .iso_req(cpu_iso), .pwr_req(cpu_pwr_en));
  irq_ctrl u_irq (.clk(clk), .rst_n(rst_n), .irq(irq), .count(irq_count));
endmodule
"""
TOP5_OK = """module top (input wire clk, input wire rst_n, input wire sleep, output wire [7:0] irq_count);
  wire [3:0] cnt;
  wire       irq, cpu_pwr_en, cpu_iso;
  // Controls come from the always-on PMU.
  pmu      u_pmu (.clk(clk), .rst_n(rst_n), .sleep(sleep), .cpu_pwr_en(cpu_pwr_en), .cpu_iso(cpu_iso));
  cpu      u_cpu (.clk(clk), .rst_n(rst_n), .sleep(sleep), .cnt(cnt), .irq(irq), .iso_req(), .pwr_req());
  irq_ctrl u_irq (.clk(clk), .rst_n(rst_n), .irq(irq), .count(irq_count));
endmodule
"""
LABS.append(dict(
  id="lp-s5", title="Control from the wrong domain", diff="Medium",
  problem="The power switch control and the isolation enable must keep their values while the domain they control is off. Here both come from the CPU itself: the moment the CPU powers down, they float. Isolation releases, and nothing can ever switch the CPU back on.",
  tasks=["Run the LP check and read SW_CTRL_DOMAIN and ISO_CTRL_DOMAIN.",
         "In top (design.v), drive cpu_pwr_en and cpu_iso from the always-on PMU instead of the CPU.",
         "Run until the check is clean."],
  learn="Every low-power control (switch enable, isolation enable, save/restore) must come from a domain that is on whenever it is needed.",
  files={"design.v": CPU5 + "\n" + PMU + "\n" + IRQC + "\n" + TOP5_BAD, "design.upf": UPF_DOMAINS + UPF_PST + ISO_OK}, order=["design.v", "design.upf"],
  solution={"design.v": CPU5 + "\n" + PMU + "\n" + IRQC + "\n" + TOP5_OK},
  actions=["check"],
  quiz=[dict(q="Why can the CPU never wake up in the original design?", options=["Its clock stops", "Its power switch control comes from the CPU itself; once off, the control floats and nobody can turn the switch back on", "The PMU is broken", "Isolation clamps the clock"], answer=1, explain="A domain cannot switch itself back on. The enable of a power switch must come from an always-on controller."),
        dict(q="Which of these must be driven from an always-on domain?", options=["Only the power switch enable", "Switch enable, isolation enable, and retention save/restore", "Only isolation", "None, the tools handle it"], answer=1, explain="All of them have to hold their value while the controlled domain is off.")],
))

# ---------------------------------------------------------------------------------- s6
CPU6 = """// CPU core (switchable PD_CPU). Some state must survive power-down, some is rebuilt.
module cpu (input  wire       clk, input wire rst_n,
            output reg  [7:0] pc,          // lp: retain    program counter: resume where we stopped
            output reg  [7:0] cfg,         // lp: retain    configuration written once by software
            output reg  [7:0] scratch,     // lp: rebuild   temporary results, recomputed after wake-up
            output reg  [3:0] fifo_cnt,    // lp: rebuild   FIFO is empty after wake-up anyway
            output wire       irq);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin pc <= 0; cfg <= 8'h5A; scratch <= 0; fifo_cnt <= 0; end
    else begin pc <= pc + 1; scratch <= scratch ^ pc; fifo_cnt <= fifo_cnt + 1; end
  assign irq = (pc == 8'hFF);
endmodule
"""
TOP6 = """module top (input wire clk, input wire rst_n, input wire sleep, output wire [7:0] irq_count);
  wire [7:0] pc, cfg, scratch; wire [3:0] fifo_cnt;
  wire       irq, cpu_pwr_en, cpu_iso;
  pmu      u_pmu (.clk(clk), .rst_n(rst_n), .sleep(sleep), .cpu_pwr_en(cpu_pwr_en), .cpu_iso(cpu_iso));
  cpu      u_cpu (.clk(clk), .rst_n(rst_n), .pc(pc), .cfg(cfg), .scratch(scratch), .fifo_cnt(fifo_cnt), .irq(irq));
  irq_ctrl u_irq (.clk(clk), .rst_n(rst_n), .irq(irq), .count(irq_count));
  // always-on save/restore pulses for retention (from a sequencer not shown)
  reg cpu_save, cpu_restore;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin cpu_save <= 0; cpu_restore <= 0; end
    else begin cpu_save <= sleep && !cpu_iso; cpu_restore <= !sleep && cpu_iso && cpu_pwr_en; end
endmodule
"""
RET6_OK = """
# ---- retention: only the state that cannot be rebuilt ----
set_retention RET_CPU -domain PD_CPU -elements {u_cpu/pc u_cpu/cfg} -retention_power_net VDD
set_retention_control RET_CPU -domain PD_CPU \\
  -save_signal {cpu_save high} -restore_signal {cpu_restore high}
"""
LABS.append(dict(
  id="lp-s6", title="Retention", diff="Medium",
  problem="When the CPU sleeps, all its flops lose their values. Some state is cheap to rebuild (a scratch register, an empty FIFO). Some is not: the program counter and the configuration written by software. Retention flops keep a copy on an always-on supply, but each one costs area and leakage, so you retain only what you must.",
  tasks=["Run the LP check and read RET_MISSING: which registers must survive power-down?",
         "Add set_retention and set_retention_control (the top already makes cpu_save and cpu_restore).",
         "Try retaining the whole domain first: read the warnings. Then retain only what is needed, until there are no errors and no warnings."],
  learn="Write set_retention with -elements and set_retention_control, and weigh retention against rebuilding state after wake-up.",
  files={"design.v": CPU6 + "\n" + PMU + "\n" + IRQC + "\n" + TOP6, "design.upf": UPF_DOMAINS + UPF_PST + ISO_OK + "\n# TODO: keep the state that must survive power-down\n"}, order=["design.upf", "design.v"],
  solution={"design.upf": UPF_DOMAINS + UPF_PST + ISO_OK + RET6_OK},
  actions=["check"], noWarnings=True,
  quiz=[dict(q="How many retention flops does the clean solution use?", options=["8", "16", "28", "4"], answer=1, explain="pc (8) + cfg (8) = 16. Retaining everything would cost 28, with 12 of them holding values that are rebuilt anyway."),
        dict(q="Why does retention need its own always-on supply?", options=["For speed", "The shadow latch must stay powered while the domain's main supply is off", "To drive the clock", "It doesn't"], answer=1, explain="-retention_power_net VDD: the balloon latch keeps the value on VDD while VDD_CPU is off.")],
))

# ---------------------------------------------------------------------------------- s7
ISO7_BAD = """
# ---- isolation ----
set_isolation ISO_CPU -domain PD_CPU -applies_to outputs -clamp_value 0 -location self
set_isolation_control ISO_CPU -domain PD_CPU -isolation_signal cpu_iso -isolation_sense high
"""
LABS.append(dict(
  id="lp-s7", title="Isolation cell on the wrong supply", diff="Medium",
  problem="An isolation cell is a gate, and a gate needs power. If it sits inside the domain it protects and runs from that domain's supply, it switches off at the same moment as the signals it should clamp. The strategy looks right on paper, and protects nothing.",
  tasks=["Run the LP check and read ISO_SUPPLY: which supply powers the isolation cells?",
         "Power them from the always-on supply: use -isolation_power_net VDD, or place them in the parent with -location parent.",
         "Run until the check is clean."],
  learn="Where isolation cells sit (-location) and which supply powers them (-isolation_power_net).",
  files={"design.v": DESIGN1, "design.upf": UPF_DOMAINS + UPF_PST + ISO7_BAD}, order=["design.upf", "design.v"],
  solution={"design.upf": UPF_DOMAINS + UPF_PST + ISO7_BAD.replace("-clamp_value 0 -location self", "-clamp_value 0 -isolation_power_net VDD -location self")},
  actions=["check"],
  quiz=[dict(q="With -location self and no -isolation_power_net, which supply powers the isolation cells here?", options=["VDD", "VDD_CPU, the supply of the domain being switched off", "VSS", "Both"], answer=1, explain="Inside PD_CPU the default supply is the domain's own primary supply, VDD_CPU, which is off exactly when isolation is needed."),
        dict(q="Which fix also works?", options=["-clamp_value 1", "-location parent, so the cells sit in always-on PD_TOP and use its supply", "Removing the PST", "Adding a level shifter"], answer=1, explain="In the parent the cells get PD_TOP's supply VDD, which stays on.")],
))

# ---------------------------------------------------------------------------------- s8
DESIGN8 = """// CPU core (PD_CPU, switchable from VDD)
module cpu (input wire clk, input wire rst_n, input wire [7:0] rdata, output reg [7:0] acc, output wire irq);
  always @(posedge clk or negedge rst_n) if (!rst_n) acc <= 0; else acc <= acc + rdata;
  assign irq = (acc == 8'hFF);
endmodule
// Tightly coupled memory (PD_MEM). Its power switch is fed from VDD_CPU, not VDD.
module tcm (input wire clk, input wire rst_n, output reg [7:0] rdata);
  always @(posedge clk or negedge rst_n) if (!rst_n) rdata <= 0; else rdata <= rdata + 3;
endmodule
// DMA engine (always on): reads the memory status
module dma (input wire clk, input wire rst_n,
            input wire [7:0] mem_data,   // memory read data (isolated while PD_MEM is off)
            output reg [7:0] copied);
  always @(posedge clk or negedge rst_n) if (!rst_n) copied <= 0; else copied <= mem_data;
endmodule
""" + "\n" + PMU.replace("module pmu", "module pmu").replace("output reg  cpu_iso);", "output reg  cpu_iso,\n            output reg  mem_pwr_en);").replace("if (!rst_n) begin cpu_pwr_en <= 1; cpu_iso <= 0; end", "if (!rst_n) begin cpu_pwr_en <= 1; cpu_iso <= 0; mem_pwr_en <= 1; end") + """
module top (input wire clk, input wire rst_n, input wire sleep, output wire [7:0] irq_count, output wire [7:0] copied);
  wire [7:0] rdata, acc; wire irq, cpu_pwr_en, cpu_iso, mem_pwr_en;
  pmu      u_pmu (.clk(clk), .rst_n(rst_n), .sleep(sleep), .cpu_pwr_en(cpu_pwr_en), .cpu_iso(cpu_iso), .mem_pwr_en(mem_pwr_en));
  cpu      u_cpu (.clk(clk), .rst_n(rst_n), .rdata(rdata), .acc(acc), .irq(irq));
  tcm      u_tcm (.clk(clk), .rst_n(rst_n), .rdata(rdata));
  dma      u_dma (.clk(clk), .rst_n(rst_n), .mem_data(rdata), .copied(copied));
  irq_ctrl u_irq (.clk(clk), .rst_n(rst_n), .irq(irq), .count(irq_count));
endmodule
"""
UPF8_HEAD = """# ---- domains ----
create_power_domain PD_TOP -include_scope
create_power_domain PD_CPU -elements {u_cpu}
create_power_domain PD_MEM -elements {u_tcm}
create_supply_net VDD
create_supply_net VDD_CPU
create_supply_net VDD_MEM
set_domain_supply_net PD_TOP -primary_power_net VDD     -primary_ground_net VSS
set_domain_supply_net PD_CPU -primary_power_net VDD_CPU -primary_ground_net VSS
set_domain_supply_net PD_MEM -primary_power_net VDD_MEM -primary_ground_net VSS

# ---- switches: VDD -> VDD_CPU -> VDD_MEM (the memory hangs off the CPU rail) ----
create_power_switch SW_CPU -domain PD_CPU -input_supply_port {in VDD} -output_supply_port {out VDD_CPU} \\
  -control_port {en cpu_pwr_en} -on_state {on in {en}}
create_power_switch SW_MEM -domain PD_MEM -input_supply_port {in VDD_CPU} -output_supply_port {out VDD_MEM} \\
  -control_port {en mem_pwr_en} -on_state {on in {en}}

# ---- isolation of everything leaving PD_CPU and PD_MEM ----
set_isolation ISO_CPU -domain PD_CPU -applies_to outputs -clamp_value 0 -isolation_power_net VDD -location parent
set_isolation_control ISO_CPU -domain PD_CPU -isolation_signal cpu_iso -isolation_sense high
set_isolation ISO_MEM -domain PD_MEM -applies_to outputs -clamp_value 0 -isolation_power_net VDD -location parent
set_isolation_control ISO_MEM -domain PD_MEM -isolation_signal cpu_iso -isolation_sense high

# ---- power states ----
add_port_state VDD     -state {ON 1.0}
add_port_state VDD_CPU -state {ON 1.0} -state {OFF off}
add_port_state VDD_MEM -state {ON 1.0} -state {OFF off}
create_pst chip -supplies {VDD VDD_CPU VDD_MEM}
add_pst_state RUN      -pst chip -state {ON ON  ON}
add_pst_state CPU_IDLE -pst chip -state {ON ON  OFF}
add_pst_state SLEEP    -pst chip -state {ON OFF OFF}
"""
UPF8_BAD = UPF8_HEAD + """add_pst_state MEM_ONLY -pst chip -state {ON OFF ON}     # keep the memory for the DMA while the CPU sleeps
"""
LABS.append(dict(
  id="lp-s8", title="Illegal power states", diff="Medium",
  problem="The power state table lists every combination of supplies the chip may be in. Verification and implementation tools trust it: a state that cannot really happen makes them check impossible cases, and a state that breaks a dependency hides a real bug. Here someone added a state to keep the memory alive while the CPU sleeps.",
  tasks=["Run the LP check and read the PST_ILLEGAL errors on MEM_ONLY.",
         "Work out why MEM_ONLY cannot exist with this power network.",
         "Make the PST legal by removing the impossible state, and run until the check is clean. Then answer the quiz: what would it take to make that state possible?"],
  learn="Read a power state table critically: supply dependencies through switches, and blocks that need another domain on.",
  files={"design.v": IRQC + "\n" + DESIGN8, "design.upf": UPF8_BAD}, order=["design.upf", "design.v"],
  solution={"design.upf": UPF8_HEAD},
  actions=["check"],
  quiz=[dict(q="Why is MEM_ONLY impossible?", options=["The memory is too big", "VDD_MEM comes through SW_MEM from VDD_CPU, so it cannot be on while VDD_CPU is off", "The DMA is off", "The clock stops"], answer=1, explain="SW_MEM's input supply is VDD_CPU. With VDD_CPU off the memory switch has nothing to pass on."),
        dict(q="The team really wants the memory kept on while the CPU sleeps. What change to the power network makes MEM_ONLY a legal state?", options=["Add -state {ON 1.0} to VDD_CPU", "Feed SW_MEM from the always-on VDD instead of VDD_CPU", "Isolate the memory outputs with clamp 1", "Add a level shifter"], answer=1, explain="With SW_MEM fed from VDD, the memory rail no longer depends on the CPU rail, so ON/OFF/ON becomes physically possible. That is a change to the supply network (and the floorplan), not something the PST can declare on its own.")],
))

# ---------------------------------------------------------------------------------- s9
DESIGN9 = """// Wake-up timer (always on)
module wake_timer (input wire clk, input wire rst_n, output reg wake);
  reg [3:0] t;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin t <= 0; wake <= 0; end else begin t <= t + 1; wake <= (t == 4'd9); end
endmodule
// DSP (switchable PD_DSP). On the floorplan it sits between the timer and the PMU,
// so the wake signal was routed through it.
module dsp (input wire clk, input wire rst_n, input wire wake_in, output wire wake_out, output reg [7:0] y, output wire done);
  always @(posedge clk or negedge rst_n) if (!rst_n) y <= 0; else y <= y + 1;
  assign done = (y == 8'hFF);
  assign wake_out = wake_in;          // feedthrough
endmodule
// Always-on PMU: wakes the DSP on 'wake'
module dsp_pmu (input wire clk, input wire rst_n, input wire wake, input wire done,  // lp: off_value=0
                output reg dsp_pwr_en, output reg dsp_iso);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin dsp_pwr_en <= 1; dsp_iso <= 0; end
    else if (wake) begin dsp_pwr_en <= 1; if (dsp_pwr_en) dsp_iso <= 0; end
    else if (done) begin dsp_iso <= 1; if (dsp_iso) dsp_pwr_en <= 0; end
endmodule
"""
TOP9_BAD = """module top (input wire clk, input wire rst_n, output wire [7:0] y);
  wire wake, wake_thru, done, dsp_pwr_en, dsp_iso;
  wake_timer u_tmr (.clk(clk), .rst_n(rst_n), .wake(wake));
  dsp        u_dsp (.clk(clk), .rst_n(rst_n), .wake_in(wake), .wake_out(wake_thru), .y(y), .done(done));
  dsp_pmu    u_pmu (.clk(clk), .rst_n(rst_n), .wake(wake_thru), .done(done), .dsp_pwr_en(dsp_pwr_en), .dsp_iso(dsp_iso));
endmodule
"""
TOP9_OK = """module top (input wire clk, input wire rst_n, output wire [7:0] y);
  wire wake, done, dsp_pwr_en, dsp_iso;
  wake_timer u_tmr (.clk(clk), .rst_n(rst_n), .wake(wake));
  dsp        u_dsp (.clk(clk), .rst_n(rst_n), .wake_in(wake), .wake_out(), .y(y), .done(done));
  dsp_pmu    u_pmu (.clk(clk), .rst_n(rst_n), .wake(wake), .done(done), .dsp_pwr_en(dsp_pwr_en), .dsp_iso(dsp_iso));
endmodule
"""
UPF9 = """create_power_domain PD_TOP -include_scope
create_power_domain PD_DSP -elements {u_dsp}
create_supply_net VDD
create_supply_net VDD_DSP
set_domain_supply_net PD_TOP -primary_power_net VDD     -primary_ground_net VSS
set_domain_supply_net PD_DSP -primary_power_net VDD_DSP -primary_ground_net VSS
create_power_switch SW_DSP -domain PD_DSP -input_supply_port {in VDD} -output_supply_port {out VDD_DSP} \\
  -control_port {en dsp_pwr_en} -on_state {on in {en}}
set_isolation ISO_DSP -domain PD_DSP -applies_to outputs -clamp_value 0 -isolation_power_net VDD -location parent
set_isolation_control ISO_DSP -domain PD_DSP -isolation_signal dsp_iso -isolation_sense high
add_port_state VDD     -state {ON 1.0}
add_port_state VDD_DSP -state {ON 1.0} -state {OFF off}
create_pst chip -supplies {VDD VDD_DSP}
add_pst_state RUN   -pst chip -state {ON ON}
add_pst_state SLEEP -pst chip -state {ON OFF}
"""
LABS.append(dict(
  id="lp-s9", title="Signal routed through an off domain", diff="Medium",
  problem="The wake-up signal goes from an always-on timer to the always-on PMU, but it was wired through the DSP because the DSP sits between them. When the DSP is off, the wake signal is cut, and the DSP can never be woken. Isolation does not help: it would clamp the wake signal to 0.",
  tasks=["Run the LP check and read the FEEDTHROUGH error.",
         "In top, connect the PMU's wake input straight to the timer's wake net and leave the DSP's wake_out unconnected.",
         "Run until the check is clean."],
  learn="Spot feedthroughs in switchable domains and route always-on signals around them (or through always-on buffers).",
  files={"design.v": DESIGN9 + "\n" + TOP9_BAD, "design.upf": UPF9}, order=["design.v", "design.upf"],
  solution={"design.v": DESIGN9 + "\n" + TOP9_OK},
  actions=["check"],
  quiz=[dict(q="Why can't isolation fix a feedthrough?", options=["Isolation is too slow", "It would clamp the wake signal to a constant while the DSP is off, which is exactly when it is needed", "Isolation only works on buses", "It can, with clamp 1"], answer=1, explain="A clamped wake signal never pulses, so the PMU never wakes the DSP. The signal needs a path that stays powered."),
        dict(q="In a real flow, what do physical-design tools insert when a net must pass over a switchable domain?", options=["Isolation cells", "Always-on buffers powered from the always-on supply (secondary power pin)", "Level shifters", "Retention flops"], answer=1, explain="Always-on buffers sit in the switchable area but take their power from the always-on rail, so the net stays alive.")],
))

# ---------------------------------------------------------------------------------- s10
UPF10 = """create_power_domain PD_TOP -include_scope
create_power_domain PD_CPU -elements {u_cpu}
create_supply_net VDD
create_supply_net VDD_CPU
set_domain_supply_net PD_TOP -primary_power_net VDD     -primary_ground_net VSS
set_domain_supply_net PD_CPU -primary_power_net VDD_CPU -primary_ground_net VSS
create_power_switch SW_CPU -domain PD_CPU -input_supply_port {in VDD_LV} -output_supply_port {out VDD_CPU} \\
  -control_port {en cpu_pwr_en} -on_state {on in {en}}
create_supply_net VDD_LV
add_port_state VDD     -state {HV 1.0}
add_port_state VDD_LV  -state {LV 0.8}
add_port_state VDD_CPU -state {LV 0.8} -state {OFF off}
create_pst chip -supplies {VDD VDD_LV VDD_CPU}
add_pst_state RUN   -pst chip -state {HV LV LV}
add_pst_state SLEEP -pst chip -state {HV LV OFF}
"""
ISOLS10_BAD = """
set_isolation ISO_CPU -domain PD_CPU -applies_to outputs -clamp_value 0 -isolation_power_net VDD -location parent
set_isolation_control ISO_CPU -domain PD_CPU -isolation_signal cpu_iso -isolation_sense high
set_level_shifter LS_CPU -domain PD_CPU -applies_to outputs -rule low_to_high -location self
"""
LABS.append(dict(
  id="lp-s10", title="Level shifter plus isolation together", diff="Hard",
  problem="The CPU runs at 0.8 V and can be switched off; the rest of the chip is at 1.0 V and always on. Its outputs need both isolation and level shifting. Here the isolation sits in the parent and the level shifter inside the CPU domain: the shifter is unpowered whenever isolation is needed, and the path between them is neither shifted nor clamped safely. The standard answer is one cell that does both: an enable level shifter (ELS).",
  tasks=["Run the LP check and read ISO_LS_LOCATION.",
         "Put the level shifter in the same place as the isolation (the parent), so the tools can use an enable level shifter.",
         "Run until the check is clean."],
  learn="Crossings that are both switchable and multi-voltage, and why isolation and level shifting are placed together (enable level shifters).",
  files={"design.v": DESIGN1, "design.upf": UPF10 + ISOLS10_BAD}, order=["design.upf", "design.v"],
  solution={"design.upf": UPF10 + ISOLS10_BAD.replace("-location self", "-location parent")},
  actions=["check"],
  quiz=[dict(q="What is an enable level shifter (ELS)?", options=["A level shifter with a clock", "One cell that shifts the level and clamps its output when its enable is active", "Two isolation cells", "A power switch"], answer=1, explain="An ELS combines both jobs, runs its output stage from the always-on (receiving) supply and is placed on the receiving side."),
        dict(q="Why is a level shifter inside the switchable domain (-location self) a problem here?", options=["It is too big", "Its input side is unpowered whenever PD_CPU is off, so the path to the isolation cell carries an undefined level", "It changes the clamp value", "It is not a problem"], answer=1, explain="With the shifter inside PD_CPU, the segment from the shifter to the isolation cell can float while the CPU is off.")],
))

# ---------------------------------------------------------------------------------- s11
CELLS11 = """// Low-power library cells (read-only). A = data in, EN = isolation enable, Y = out.
// The (* supply = "..." *) attribute on an instance says which rail powers the cell.
module ISO_LO (input wire A, input wire EN, output wire Y); assign Y = EN ? 1'b0 : A; endmodule   // clamp 0
module ISO_HI (input wire A, input wire EN, output wire Y); assign Y = EN ? 1'b1 : A; endmodule   // clamp 1
module LS_LH  (input wire A, output wire Y); assign Y = A; endmodule                             // 0.8 V -> 1.0 V
module ELS_LO (input wire A, input wire EN, output wire Y); assign Y = EN ? 1'b0 : A; endmodule   // shift + clamp 0
module ELS_HI (input wire A, input wire EN, output wire Y); assign Y = EN ? 1'b1 : A; endmodule   // shift + clamp 1
"""
NET11_HEAD = """// Post-synthesis netlist of the top level (the blocks are kept as RTL).
module cpu (input wire clk, input wire rst_n, output wire irq, output wire bus_req_n, output wire busy);
  reg [3:0] c; always @(posedge clk or negedge rst_n) if (!rst_n) c <= 0; else c <= c + 1;
  assign irq = (c == 4'd15); assign bus_req_n = !(c[1:0] == 2'd3); assign busy = c[3];
endmodule
module soc_aon (input wire clk, input wire rst_n,
                input wire irq,         // lp: off_value=0
                input wire bus_req_n,   // lp: off_value=1
                input wire busy,        // lp: off_value=0
                output reg [7:0] status);
  always @(posedge clk or negedge rst_n) if (!rst_n) status <= 0; else status <= {5'd0, irq, !bus_req_n, busy};
endmodule
""" + PMU + """
module top (input wire clk, input wire rst_n, input wire sleep, output wire [7:0] status);
  wire irq, bus_req_n, busy, cpu_pwr_en, cpu_iso;
  wire irq_i, req_i, busy_i;
  pmu     u_pmu (.clk(clk), .rst_n(rst_n), .sleep(sleep), .cpu_pwr_en(cpu_pwr_en), .cpu_iso(cpu_iso));
  cpu     u_cpu (.clk(clk), .rst_n(rst_n), .irq(irq), .bus_req_n(bus_req_n), .busy(busy));
"""
NET11_BAD = NET11_HEAD + """  // inserted low-power cells
  (* supply = "VDD" *)     ISO_LO u_iso_irq (.A(irq),       .EN(cpu_iso), .Y(irq_i));
  (* supply = "VDD_CPU" *) ELS_LO u_els_req (.A(bus_req_n), .EN(cpu_iso), .Y(req_i));
  soc_aon u_aon (.clk(clk), .rst_n(rst_n), .irq(irq_i), .bus_req_n(req_i), .busy(busy), .status(status));
endmodule
"""
NET11_OK = NET11_HEAD + """  // inserted low-power cells: every CPU output is shifted (0.8 V -> 1.0 V) and clamped
  (* supply = "VDD" *) ELS_LO u_els_irq  (.A(irq),       .EN(cpu_iso), .Y(irq_i));
  (* supply = "VDD" *) ELS_HI u_els_req  (.A(bus_req_n), .EN(cpu_iso), .Y(req_i));
  (* supply = "VDD" *) ELS_LO u_els_busy (.A(busy),      .EN(cpu_iso), .Y(busy_i));
  soc_aon u_aon (.clk(clk), .rst_n(rst_n), .irq(irq_i), .bus_req_n(req_i), .busy(busy_i), .status(status));
endmodule
"""
UPF11 = UPF10 + """
set_isolation ISO_LO -domain PD_CPU -applies_to outputs -elements {u_cpu/irq u_cpu/busy} \\
  -clamp_value 0 -isolation_power_net VDD -location parent
set_isolation_control ISO_LO -domain PD_CPU -isolation_signal cpu_iso -isolation_sense high
set_isolation ISO_HI -domain PD_CPU -applies_to outputs -elements {u_cpu/bus_req_n} \\
  -clamp_value 1 -isolation_power_net VDD -location parent
set_isolation_control ISO_HI -domain PD_CPU -isolation_signal cpu_iso -isolation_sense high
set_level_shifter LS_CPU -domain PD_CPU -applies_to outputs -rule low_to_high -location parent
"""
LABS.append(dict(
  id="lp-s11", title="Check the netlist against the UPF", diff="Hard",
  problem="The UPF is the plan; the netlist is what synthesis actually built. Low-power cells get dropped, swapped or hooked to the wrong rail when constraints or libraries are off, so sign-off always checks the netlist against the power intent: every crossing has the right cell, with the right clamp, on the right supply.",
  tasks=["Run the LP check on the netlist: read every NL_ error.",
         "Fix the netlist in design.v: use enable level shifters (ELS_LO / ELS_HI) where a CPU output needs both isolation and level shifting, with the clamp the UPF asks for.",
         "Put every cell on the always-on supply VDD, and run until the check is clean."],
  learn="Verify inserted isolation and level-shifter cells against the UPF: cell type, clamp value, enable and supply.",
  files={"design.v": NET11_BAD, "lp_cells.v": CELLS11, "design.upf": UPF11}, order=["design.v", "design.upf", "lp_cells.v"], readonly=["lp_cells.v", "design.upf"],
  solution={"design.v": NET11_OK},
  actions=["check"],
  quiz=[dict(q="u_iso_irq is an ISO_LO with the right clamp. Why is it still wrong?", options=["Wrong supply", "It isolates but does not level-shift: irq goes 0.8 V -> 1.0 V", "Wrong enable", "Nothing is wrong"], answer=1, explain="irq crosses from 0.8 V to 1.0 V, so it needs shifting as well as clamping: an ELS_LO."),
        dict(q="What does supply = VDD_CPU on an isolation cell mean in practice?", options=["Nothing", "The cell switches off with the CPU, so it cannot clamp when it must", "Faster isolation", "Lower leakage, which is good"], answer=1, explain="The same bug as lab lp-s7, found in the netlist this time: the clamping cell must stay powered.")],
))
