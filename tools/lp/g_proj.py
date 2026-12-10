# Track E: capstone (write the whole UPF) and a self-check quiz.
import g_sim as S
TRACK = ("lp-proj", "Capstone & self-check", "Write the complete power intent for a small SoC, then test yourself on the whole topic.")

CPU = """// CPU core (switchable domain PD_CPU)
module cpu (input wire clk, input wire rst_n,
            output reg  [7:0] pc,        // lp: retain   must survive sleep
            output wire       irq,       // active-high interrupt
            output wire       req_n);    // active-low bus request
  always @(posedge clk or negedge rst_n)
    if (!rst_n) pc <= 0; else pc <= pc + 1;
  assign irq   = (pc[3:0] == 4'd15);
  assign req_n = !(pc[1:0] == 2'd2);
endmodule
"""
ARB = """// Bus arbiter (always on): grants the bus while req_n is low
module arbiter (input wire clk, input wire rst_n,
                input wire req_n,            // lp: off_value=1
                output reg grant);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) grant <= 0; else grant <= !req_n;
endmodule
"""
TOP = """module top (input wire clk, input wire rst_n, input wire sleep, output wire [7:0] irq_count, output wire grant);
  wire [7:0] pc;
  wire irq, req_n, cpu_pwr_en, cpu_iso, cpu_rst_n, cpu_save, cpu_restore;
  pmu      u_pmu (.clk(clk), .rst_n(rst_n), .sleep(sleep), .cpu_pwr_en(cpu_pwr_en), .cpu_iso(cpu_iso),
                  .cpu_rst_n(cpu_rst_n), .cpu_save(cpu_save), .cpu_restore(cpu_restore));
  cpu      u_cpu (.clk(clk), .rst_n(cpu_rst_n), .pc(pc), .irq(irq), .req_n(req_n));
  irq_ctrl u_irq (.clk(clk), .rst_n(rst_n), .irq(irq), .count(irq_count));
  arbiter  u_arb (.clk(clk), .rst_n(rst_n), .req_n(req_n), .grant(grant));
endmodule
"""
DESIGN = CPU + "\n" + S.IRQC + "\n" + ARB + "\n" + TOP
UPF_START = """# Capstone: write the complete power intent for this design.
#   - PD_CPU (u_cpu) can be switched off; everything else is always on, at 1.0 V
#   - the PMU drives cpu_pwr_en, cpu_iso, cpu_save, cpu_restore (see pmu.v)
#   - the program counter must survive sleep
#   - irq is active high, req_n is active low
# You need: supplies, a power switch, power states, isolation and retention.

create_power_domain PD_TOP -include_scope
create_power_domain PD_CPU -elements {u_cpu}

# TODO
"""
UPF_SOL = """# Capstone: complete power intent.
create_power_domain PD_TOP -include_scope
create_power_domain PD_CPU -elements {u_cpu}

create_supply_net VDD
create_supply_net VDD_CPU
set_domain_supply_net PD_TOP -primary_power_net VDD     -primary_ground_net VSS
set_domain_supply_net PD_CPU -primary_power_net VDD_CPU -primary_ground_net VSS

create_power_switch SW_CPU -domain PD_CPU \\
  -input_supply_port {in VDD} -output_supply_port {out VDD_CPU} \\
  -control_port {en cpu_pwr_en} -on_state {on in {en}}

add_port_state VDD     -state {ON 1.0}
add_port_state VDD_CPU -state {ON 1.0} -state {OFF off}
create_pst chip -supplies {VDD VDD_CPU}
add_pst_state RUN   -pst chip -state {ON ON}
add_pst_state SLEEP -pst chip -state {ON OFF}

set_isolation ISO_LO -domain PD_CPU -applies_to outputs -elements {u_cpu/irq u_cpu/pc} \\
  -clamp_value 0 -isolation_power_net VDD -location parent
set_isolation_control ISO_LO -domain PD_CPU -isolation_signal cpu_iso -isolation_sense high
set_isolation ISO_HI -domain PD_CPU -applies_to outputs -elements {u_cpu/req_n} \\
  -clamp_value 1 -isolation_power_net VDD -location parent
set_isolation_control ISO_HI -domain PD_CPU -isolation_signal cpu_iso -isolation_sense high

set_retention RET_CPU -domain PD_CPU -elements {u_cpu/pc} -retention_power_net VDD
set_retention_control RET_CPU -domain PD_CPU -save_signal {cpu_save high} -restore_signal {cpu_restore high}
"""
TB = S.TB_RET.replace("""  wire [7:0] irq_count;""", """  wire [7:0] irq_count; wire grant;
  integer bad_grant; initial bad_grant = 0;
  always @(posedge clk) if (dut.cpu_pwr_en === 1'b0 && grant === 1'b1) bad_grant = bad_grant + 1;""").replace(
  ".irq_count(irq_count));", ".irq_count(irq_count), .grant(grant));").replace(
  """    else if (pc_lost)""", """    else if (bad_grant) $display("FAIL: the bus was granted to the CPU while it was powered off (%0d cycles)", bad_grant);
    else if (pc_lost)""")

LABS = [dict(
  id="lp-cap", title="Capstone: write the whole UPF", diff="Hard",
  problem="Put it all together. The RTL and the power controller are done; the power intent is not. Write the complete UPF for this SoC from scratch: supplies, the power switch, the power state table, isolation with the right clamp for each signal, and retention for the state that must survive. It must pass the static check and power-aware simulation.",
  tasks=["Read design.v and pmu.v: which domain switches, which signals cross, which state must survive, what each receiver needs while the CPU is off.",
         "Write design.upf. Run the Low-power check until it is clean.",
         "Run the Power-aware simulation until the testbench passes with no LP errors. Both steps must pass."],
  learn="Write a complete UPF for a switchable domain with isolation and retention, and sign it off with static and dynamic checks.",
  files={"design.upf": UPF_START, "design.v": DESIGN, "pmu.v": S.PMU_RET_OK, "tb.v": TB},
  order=["design.upf", "design.v", "pmu.v", "tb.v"], readonly=["design.v", "pmu.v", "tb.v"],
  solution={"design.upf": UPF_SOL},
  actions=["check", "sim"], require=["check", "sim"],
  wave=["clk", "sleep", "dut.cpu_iso", "dut.cpu_save", "dut.cpu_pwr_en", "dut.cpu_restore", "dut.u_cpu.pc", "dut.req_n", "grant", "irq_count"],
  quiz=[dict(q="Which output of u_cpu needs clamp 1?", options=["irq", "pc", "req_n", "None"], answer=2, explain="req_n is active low: 1 means 'no request'. Clamping it to 0 would grant the bus to a sleeping CPU, which the testbench checks."),
        dict(q="Why does the reference solution isolate pc although only u_cpu's own logic reads it in this design?", options=["It is required by UPF", "It is a top-level output net of u_cpu; isolating every output keeps the always-on side safe if anyone connects to it later", "Retention needs it", "It does not matter for power"], answer=1, explain="In this design pc has no always-on reader, so isolating it is optional; covering all outputs is the safe default (and costs a few cells).")],
)]

QUIZ = [
  dict(q="What does a power state table (PST) describe?", options=["Clock frequencies", "Every legal combination of supply states (on, off, voltage) the chip may be in", "The power of each block", "The order of power-up"], answer=1, explain="Tools check isolation, level shifting and retention against every PST state; a missing or extra state changes what gets checked."),
  dict(q="A signal goes from an always-on 1.0 V domain into a switchable 0.8 V domain. What does it need?", options=["Isolation", "Nothing in this direction for isolation; possibly a high-to-low level shifter, depending on the library", "Retention", "A power switch"], answer=1, explain="Isolation protects receivers that stay on from a source that may be off. Here the source is always on."),
  dict(q="Where are isolation cells for a switchable domain's outputs usually placed?", options=["Inside the switchable domain on its own supply", "In the receiving (always-on) domain, or inside with an always-on secondary supply", "In the PMU", "Anywhere"], answer=1, explain="The cell must be powered when the source is off: -location parent, or -isolation_power_net with an always-on supply."),
  dict(q="Correct power-down order for a domain with retention?", options=["Power off, save, isolate", "Isolate, save, (stop clock / assert reset), power off", "Save, power off, isolate", "Reset, power off"], answer=1, explain="Clamp first, save while powered, then remove power."),
  dict(q="Correct power-up order?", options=["Release isolation, power on, restore", "Power on, wait for the supply, reset, restore, release isolation", "Restore, power on", "Power on and release isolation together"], answer=1, explain="Isolation stays until the domain holds valid state again."),
  dict(q="Power-aware simulation shows X on an always-on counter only after a sleep. The most likely cause?", options=["A clock bug", "A crossing from the switchable domain without isolation (or isolation released too early)", "Retention is too big", "The level shifter is missing"], answer=1, explain="The switched-off domain's outputs are X; an unclamped one reaches the counter."),
  dict(q="Clock gating saves which kind of power?", options=["Leakage", "Dynamic power in the clock tree and flop clock pins (and downstream data)", "Short-circuit only", "None"], answer=1, explain="It stops clock edges; leakage needs power gating, multi-Vt or lower voltage."),
  dict(q="Power gating saves which kind of power?", options=["Mostly leakage of the switched-off logic", "Clock power only", "Glitch power", "Level-shifter power"], answer=0, explain="With the supply removed, the domain's leakage almost disappears. It costs switches, isolation, retention and wake-up time."),
  dict(q="Dynamic power is proportional to", options=["V", "alpha x C x V^2 x f", "V^3", "1/f"], answer=1, explain="Activity, switched capacitance, supply squared and frequency: each technique in this lab set attacks one of these terms."),
  dict(q="When is power gating a block not worth it?", options=["Never", "When its idle periods are shorter than the break-even time or its wake-up latency would miss deadlines", "When it is small", "When it has retention"], answer=1, explain="Gate only idle periods long enough to pay back the switching overhead, and that can wake up in time."),
  dict(q="Which flop state should normally be retained?", options=["Everything", "State that is expensive or impossible to rebuild after wake-up (configuration, program counter), not temporaries", "Nothing", "Only the FIFOs"], answer=1, explain="Every retention flop costs area and always-on leakage."),
  dict(q="What does an enable level shifter combine?", options=["Retention and isolation", "Level shifting and isolation (clamping) in one cell", "Two power switches", "A clock gate and a latch"], answer=1, explain="Used where a switchable domain at one voltage drives an always-on domain at another."),
]
LABS.append(dict(
  id="lp-quiz", title="Low-power self-check quiz", diff="Medium",
  problem="Twelve questions across the whole topic: power intent, isolation and level shifting, sequencing, retention, simulation debug, and power-saving techniques. Use it to check yourself after the labs or after watching the video.",
  tasks=["Answer every question, then press Check answers.", "Read the explanation of any you missed and go back to the lab that covers it."],
  learn="Check your understanding of low-power design and verification with UPF.",
  files={}, order=[], actions=[], quiz=QUIZ,
))
