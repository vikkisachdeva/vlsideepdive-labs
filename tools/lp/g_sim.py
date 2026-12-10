# Track B: power-aware simulation. The UPF is applied to the RTL: corruption, isolation, retention, LP run-time checks.
TRACK = ("lp-sim", "Simulation checks", "Run power-aware simulation: watch state corrupt when a domain switches off, and get the power-down and wake-up sequence right.")

CPU = """// CPU core (switchable domain PD_CPU): raises irq every 16 cycles
module cpu (input wire clk, input wire rst_n, output wire irq);
  reg [3:0] cnt;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) cnt <= 0; else cnt <= cnt + 1;
  assign irq = (cnt == 4'd15);
endmodule
"""
CPU_RET = """// CPU core (switchable domain PD_CPU). The program counter must survive sleep.
module cpu (input wire clk, input wire rst_n, output reg [7:0] pc, output wire irq);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) pc <= 0; else pc <= pc + 1;
  assign irq = (pc[3:0] == 4'd15);
endmodule
"""
IRQC = """// Interrupt controller (always on). count + irq: an X on irq makes the count X.
module irq_ctrl (input wire clk, input wire rst_n,
                 input wire irq,          // lp: off_value=0
                 output reg [7:0] count);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) count <= 0; else count <= count + irq;
endmodule
"""
TOP = """module top (input wire clk, input wire rst_n, input wire sleep, output wire [7:0] irq_count);
  wire irq, cpu_pwr_en, cpu_iso, cpu_rst_n, cpu_save, cpu_restore;
  pmu      u_pmu (.clk(clk), .rst_n(rst_n), .sleep(sleep), .cpu_pwr_en(cpu_pwr_en), .cpu_iso(cpu_iso),
                  .cpu_rst_n(cpu_rst_n), .cpu_save(cpu_save), .cpu_restore(cpu_restore));
  cpu      u_cpu (.clk(clk), .rst_n(cpu_rst_n), .irq(irq));
  irq_ctrl u_irq (.clk(clk), .rst_n(rst_n), .irq(irq), .count(irq_count));
endmodule
"""
TOP_RET = TOP.replace("wire irq,", "wire [7:0] pc;\n  wire irq,").replace(".rst_n(cpu_rst_n), .irq(irq));", ".rst_n(cpu_rst_n), .pc(pc), .irq(irq));")

PMU_HEAD = """// Power management unit (always on). sleep = 1 asks for the CPU to be powered down.
module pmu (input  wire clk, input wire rst_n, input wire sleep,
            output reg  cpu_pwr_en,    // power switch: 1 = PD_CPU powered
            output reg  cpu_iso,       // isolation:    1 = CPU outputs clamped
            output reg  cpu_rst_n,     // CPU reset (active low)
            output reg  cpu_save,      // retention save pulse
            output reg  cpu_restore);  // retention restore pulse
  localparam RUN = 3'd0, ISO = 3'd1, SAVE = 3'd2, OFF = 3'd3, ON = 3'd4, RST = 3'd5, REST = 3'd6, REL = 3'd7;
  reg [2:0] s;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin s <= RUN; cpu_pwr_en <= 1; cpu_iso <= 0; cpu_rst_n <= 0; cpu_save <= 0; cpu_restore <= 0; end
    else begin
      cpu_save <= 0; cpu_restore <= 0;
      case (s)
"""
PMU_TAIL = """        default: s <= RUN;
      endcase
    end
endmodule
"""
PMU_OK_BODY = """        RUN:  begin cpu_rst_n <= 1; if (sleep) begin cpu_iso <= 1; s <= ISO; end end   // 1. isolate
        ISO:  begin cpu_pwr_en <= 0; cpu_rst_n <= 0; s <= OFF; end                      // 2. power off (reset held)
        OFF:  if (!sleep) begin cpu_pwr_en <= 1; s <= ON; end                           // 3. power on
        ON:   s <= RST;                                                                 // 4. wait: supply settles, reset still held
        RST:  begin cpu_rst_n <= 1; s <= REL; end                                       // 5. release reset
        REL:  begin cpu_iso <= 0; s <= RUN; end                                         // 6. release isolation
"""
PMU_OK = PMU_HEAD + PMU_OK_BODY + PMU_TAIL

PMU_V2_BAD = PMU_HEAD + """        RUN:  begin cpu_rst_n <= 1; if (sleep) begin cpu_pwr_en <= 0; cpu_rst_n <= 0; s <= ISO; end end
        ISO:  begin cpu_iso <= 1; s <= OFF; end
        OFF:  if (!sleep) begin cpu_iso <= 0; s <= ON; end
        ON:   begin cpu_pwr_en <= 1; s <= RST; end
        RST:  s <= REL;
        REL:  begin cpu_rst_n <= 1; s <= RUN; end
""" + PMU_TAIL

PMU_V3_STUB = """// Power management unit (always on). sleep = 1 asks for the CPU to be powered down.
module pmu (input  wire clk, input wire rst_n, input wire sleep,
            output reg  cpu_pwr_en,    // power switch: 1 = PD_CPU powered
            output reg  cpu_iso,       // isolation:    1 = CPU outputs clamped
            output reg  cpu_rst_n,     // CPU reset (active low)
            output reg  cpu_save,      // retention save pulse (not used in this lab)
            output reg  cpu_restore);  // retention restore pulse (not used in this lab)
  // TODO: replace this with a state machine that
  //   on sleep:  isolates the CPU, then switches its power off (holding its reset)
  //   on wake:   switches power on, keeps reset for a cycle, releases reset, then releases isolation
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin cpu_pwr_en <= 1; cpu_iso <= 0; cpu_rst_n <= 0; cpu_save <= 0; cpu_restore <= 0; end
    else cpu_rst_n <= 1;
endmodule
"""

PMU_V8_BAD = PMU_HEAD + """        RUN:  begin cpu_rst_n <= 1; if (sleep) begin cpu_iso <= 1; s <= ISO; end end
        ISO:  begin cpu_pwr_en <= 0; cpu_rst_n <= 0; s <= OFF; end
        OFF:  if (!sleep) begin cpu_pwr_en <= 1; cpu_rst_n <= 1; s <= REL; end     // power on and out of reset together
        REL:  begin cpu_iso <= 0; s <= RUN; end
""" + PMU_TAIL

PMU_RET_BODY_OK = """        RUN:  begin cpu_rst_n <= 1; if (sleep) begin cpu_iso <= 1; s <= ISO; end end   // 1. isolate
        ISO:  begin cpu_save <= 1; s <= SAVE; end                                       // 2. save the retained state
        SAVE: begin cpu_pwr_en <= 0; cpu_rst_n <= 0; s <= OFF; end                      // 3. power off
        OFF:  if (!sleep) begin cpu_pwr_en <= 1; s <= ON; end                           // 4. power on
        ON:   s <= RST;                                                                 // 5. reset held while the supply settles
        RST:  begin cpu_rst_n <= 1; s <= REST; end                                      // 6. release reset
        REST: begin cpu_restore <= 1; s <= REL; end                                     // 7. restore the retained state
        REL:  begin cpu_iso <= 0; s <= RUN; end                                         // 8. release isolation
"""
PMU_RET_OK = PMU_HEAD + PMU_RET_BODY_OK + PMU_TAIL
PMU_RET_BAD = PMU_HEAD + PMU_RET_BODY_OK.replace("begin cpu_save <= 1; s <= SAVE; end                                       // 2. save the retained state", "s <= SAVE;                                                                 // 2. on to power-off") + PMU_TAIL

UPF_BASE = """# ---- power domains and supplies ----
create_power_domain PD_TOP -include_scope
create_power_domain PD_CPU -elements {u_cpu}
create_supply_net VDD
create_supply_net VDD_CPU
set_domain_supply_net PD_TOP -primary_power_net VDD     -primary_ground_net VSS
set_domain_supply_net PD_CPU -primary_power_net VDD_CPU -primary_ground_net VSS

# ---- power switch: on when cpu_pwr_en = 1 ----
create_power_switch SW_CPU -domain PD_CPU \\
  -input_supply_port {in VDD} -output_supply_port {out VDD_CPU} \\
  -control_port {en cpu_pwr_en} -on_state {on in {en}}

# ---- power states ----
add_port_state VDD     -state {ON 1.0}
add_port_state VDD_CPU -state {ON 1.0} -state {OFF off}
create_pst chip -supplies {VDD VDD_CPU}
add_pst_state RUN   -pst chip -state {ON ON}
add_pst_state SLEEP -pst chip -state {ON OFF}
"""
ISO = """
# ---- isolation of the CPU outputs ----
set_isolation ISO_CPU -domain PD_CPU -applies_to outputs -clamp_value 0 \\
  -isolation_power_net VDD -location parent
set_isolation_control ISO_CPU -domain PD_CPU -isolation_signal cpu_iso -isolation_sense high
"""
RET = """
# ---- retention of the program counter ----
set_retention RET_CPU -domain PD_CPU -elements {u_cpu/pc} -retention_power_net VDD
set_retention_control RET_CPU -domain PD_CPU -save_signal {cpu_save high} -restore_signal {cpu_restore high}
"""

TB = """// Testbench: two sleep / wake-up cycles. Read-only.
module tb;
  reg clk, rst_n, sleep;
  wire [7:0] irq_count;
  integer off_cycles;
  top dut (.clk(clk), .rst_n(rst_n), .sleep(sleep), .irq_count(irq_count));
  initial clk = 0;
  always #5 clk = ~clk;
  always @(posedge clk) if (dut.cpu_pwr_en === 1'b0) off_cycles = off_cycles + 1;
%EXTRA%
  initial begin
    $dumpfile("wave.vcd"); $dumpvars(0, tb);
    off_cycles = 0; rst_n = 0; sleep = 0;
    #22  rst_n = 1;
    #300 sleep = 1;      // first sleep
    #200 sleep = 0;
    #300 sleep = 1;      // second sleep
    #150 sleep = 0;
    #300;
    $display("irq_count = %0d, CPU powered off for %0d cycles", irq_count, off_cycles);
    if (^irq_count === 1'bx) $display("FAIL: irq_count is X: an unknown interrupt reached the always-on controller");
    else if (off_cycles < 10) $display("FAIL: the CPU was never powered down");
    else if (irq_count < 3) $display("FAIL: too few interrupts: the CPU did not run again after waking up");%CHECK%
    else $display("PASS: the CPU slept twice, woke up and ran again; no X reached the always-on logic");
    $finish;
  end
endmodule
"""
TB_PLAIN = TB.replace("%EXTRA%", "").replace("%CHECK%", "")
TB_RET = TB.replace("%EXTRA%", """  // the program counter must continue where it stopped
  reg [7:0] pc_before; reg pc_lost; initial pc_lost = 0;
  always @(posedge dut.cpu_iso) pc_before = dut.u_cpu.pc;
  always @(negedge dut.cpu_iso) if ($time > 30 && !(dut.u_cpu.pc >= pc_before)) begin
    pc_lost = 1; $display("%0t: pc after wake-up is %0d (was %0d before sleep): state lost", $time, dut.u_cpu.pc, pc_before); end""").replace("%CHECK%", """
    else if (pc_lost) $display("FAIL: the program counter did not survive sleep");""")

DESIGN = CPU + "\n" + IRQC + "\n" + TOP
DESIGN_RET = CPU_RET + "\n" + IRQC + "\n" + TOP_RET
WAVE = ["clk", "sleep", "dut.cpu_iso", "dut.cpu_pwr_en", "dut.cpu_rst_n", "dut.irq", "irq_count"]

LABS = []

LABS.append(dict(
  id="lp-v1", title="See corruption, then isolate", diff="Easy",
  problem="Static checks tell you isolation is missing. Simulation shows you why it matters. In power-aware simulation every flop of a domain becomes X when its supply switches off, and its outputs float. Watch an X travel from the sleeping CPU into the always-on interrupt controller, then stop it with isolation.",
  tasks=["Run the power-aware simulation. Read the LP ERROR line and look at irq and irq_count in the waveform.",
         "Add an isolation strategy for PD_CPU to design.upf (cpu_iso is already driven by the PMU).",
         "Run again until the testbench passes with no LP errors."],
  learn="What power-aware simulation adds to plain RTL simulation: corruption of switched-off state and X on floating outputs.",
  files={"design.upf": UPF_BASE + "\n# TODO: isolate the CPU outputs while PD_CPU is off\n", "design.v": DESIGN, "pmu.v": PMU_OK, "tb.v": TB_PLAIN},
  order=["design.upf", "design.v", "pmu.v", "tb.v"], readonly=["tb.v"],
  solution={"design.upf": UPF_BASE + ISO},
  actions=["sim", "check"], require=["sim"], wave=WAVE,
  quiz=[dict(q="In the failing run, when does irq first go X?", options=["At reset", "When cpu_pwr_en falls and PD_CPU switches off", "When sleep rises", "When the CPU wakes up"], answer=1, explain="The simulator corrupts the domain the moment its switch opens: every register in u_cpu goes X, so irq = (cnt == 15) is X."),
        dict(q="Why does irq_count stay X even after the CPU wakes up and isolation is fixed later?", options=["It doesn't", "count <= count + irq: once an X is added, the register keeps X until reset", "The clock stops", "The PMU resets it"], answer=1, explain="X is sticky in arithmetic. One cycle of unisolated X is enough to ruin always-on state for good, which is exactly the silicon bug: a false count that never recovers.")],
))

LABS.append(dict(
  id="lp-v2", title="Power-down sequence order", diff="Medium",
  problem="Isolation only protects the always-on side if it is enabled before the power goes off, and released only after the power is back and stable. This PMU does both steps in the wrong order. Static checks cannot see it: the UPF is fine. Only simulation of the sequence shows it.",
  tasks=["Run the power-aware simulation and read both kinds of LP ERROR.",
         "Fix the state machine in pmu.v: isolate, then power off; power on, wait, release reset, then release isolation.",
         "Run until the testbench passes with no LP errors."],
  learn="The standard power-down and power-up sequence, and how power-aware simulation checks it at run time.",
  files={"pmu.v": PMU_V2_BAD, "design.upf": UPF_BASE + ISO, "design.v": DESIGN, "tb.v": TB_PLAIN},
  order=["pmu.v", "design.upf", "design.v", "tb.v"], readonly=["tb.v"],
  solution={"pmu.v": PMU_OK},
  actions=["sim"], wave=WAVE,
  quiz=[dict(q="What is the correct power-down order?", options=["Power off, then isolate", "Isolate, (save state), then power off", "Reset, then isolate", "Any order within one cycle"], answer=1, explain="Clamp first, so the receivers never see the outputs float; save retained state while the domain is still powered; then open the switch."),
        dict(q="And on wake-up, when may isolation be released?", options=["As soon as power-on is requested", "After the supply is stable and the domain's state is valid (reset done or state restored)", "Before power-on", "Never"], answer=1, explain="Releasing isolation while the domain still holds X (or a ramping supply) passes garbage to the always-on logic.")],
))

LABS.append(dict(
  id="lp-v3", title="Write the power sequencer", diff="Medium",
  problem="Now write the PMU yourself. It must put the CPU to sleep when sleep rises and bring it back when sleep falls, with every step in the right order, so that power-aware simulation reports no errors and the CPU keeps working after each wake-up.",
  tasks=["Run: the testbench fails because the CPU is never powered down.",
         "Write a state machine in pmu.v that drives cpu_iso, cpu_pwr_en and cpu_rst_n through the sleep and wake-up sequence.",
         "Run until the testbench passes with no LP errors. Look at the waveform to see each step one cycle apart."],
  learn="Design a power controller state machine and verify it with power-aware simulation.",
  files={"pmu.v": PMU_V3_STUB, "design.upf": UPF_BASE + ISO, "design.v": DESIGN, "tb.v": TB_PLAIN},
  order=["pmu.v", "design.upf", "design.v", "tb.v"], readonly=["tb.v", "design.upf"],
  solution={"pmu.v": PMU_OK},
  actions=["sim"], wave=WAVE,
  quiz=[dict(q="Why does the reference sequencer wait one cycle (state ON) after switching power on before releasing reset?", options=["To save power", "The switched supply needs time to ramp and settle; the domain must be reset once it is valid", "Because of the clock", "No reason"], answer=1, explain="Real switch networks take time to charge the domain's rail. Logic is undefined until it is stable, so reset is held across it."),
        dict(q="What must the sequencer do if sleep drops again while it is in the middle of powering down?", options=["Ignore it forever", "Finish the current step safely, then follow the normal wake-up order", "Release isolation at once", "Reset the whole chip"], answer=1, explain="Aborted sleeps are a classic corner case: the sequence must still pass through power-on, reset and only then release isolation.")],
))

LABS.append(dict(
  id="lp-v4", title="Retention save and restore", diff="Medium",
  problem="The program counter is retained: a shadow latch on the always-on supply keeps it while the CPU sleeps. But the shadow only holds what was saved. This PMU forgets the save pulse, so the CPU wakes up with garbage in its program counter.",
  tasks=["Run and read the LP ERROR about a power-off without a retention save.",
         "Add the save pulse to the sequence in pmu.v, after isolation and before power-off.",
         "Run until the testbench passes: the program counter continues where it stopped."],
  learn="Retention timing: save while powered and isolated, restore after power-up and reset, before isolation is released.",
  files={"pmu.v": PMU_RET_BAD, "design.upf": UPF_BASE + ISO + RET, "design.v": DESIGN_RET, "tb.v": TB_RET},
  order=["pmu.v", "design.upf", "design.v", "tb.v"], readonly=["tb.v"],
  solution={"pmu.v": PMU_RET_OK},
  actions=["sim"], wave=WAVE + ["dut.cpu_save", "dut.cpu_restore", "dut.u_cpu.pc"],
  quiz=[dict(q="Why is the restore done after reset is released, not before?", options=["It is faster", "Reset would overwrite the restored value", "Restore needs the clock stopped", "No reason"], answer=1, explain="In this design reset clears pc. Restoring first and resetting after would wipe the restored state. (Real retention flops often ignore reset for the retained bit; know your library.)"),
        dict(q="Where does the saved value live while PD_CPU is off?", options=["In the main flop", "In a shadow (balloon) latch powered by the always-on retention supply", "In the PMU", "In memory"], answer=1, explain="-retention_power_net VDD keeps the shadow latch alive while VDD_CPU is off.")],
))

CHK_STUB = """// Low-power protocol checker. Watch the power switch enable and the isolation enable
// of one domain, and count protocol violations in 'errors'.
//   Rule 1: power must not switch off (pwr_en 1 -> 0) while isolation is not enabled.
//   Rule 2: isolation must not be released (iso 1 -> 0) while the power is still off.
// Print one line per violation (start it with "CHECKER:"), and increment errors.
module lp_checker (input wire clk, input wire pwr_en, input wire iso);
  integer errors = 0;
  // TODO
endmodule
"""
CHK_OK = """// Low-power protocol checker. Watch the power switch enable and the isolation enable
// of one domain, and count protocol violations in 'errors'.
//   Rule 1: power must not switch off (pwr_en 1 -> 0) while isolation is not enabled.
//   Rule 2: isolation must not be released (iso 1 -> 0) while the power is still off.
module lp_checker (input wire clk, input wire pwr_en, input wire iso);
  integer errors = 0;
  reg pwr_q = 1'b1, iso_q = 1'b0;
  always @(posedge clk) begin
    if (pwr_q && !pwr_en && !iso) begin
      errors = errors + 1; $display("CHECKER: %0t power switched off while isolation is not enabled", $time);
    end
    if (iso_q && !iso && !pwr_en) begin
      errors = errors + 1; $display("CHECKER: %0t isolation released while the domain is still off", $time);
    end
    pwr_q <= pwr_en; iso_q <= iso;
  end
endmodule
"""
CHK_TB = """// Testbench: four power cycles, two of them wrong. Read-only.
module tb;
  reg clk = 0, pwr_en = 1, iso = 0;
  always #5 clk = ~clk;
  lp_checker chk (.clk(clk), .pwr_en(pwr_en), .iso(iso));
  task cyc(input integer n); begin repeat (n) @(negedge clk); end endtask
  initial begin
    $dumpfile("wave.vcd"); $dumpvars(0, tb);
    cyc(3);
    iso = 1; cyc(2); pwr_en = 0; cyc(5); pwr_en = 1; cyc(2); iso = 0; cyc(3);   // 1: correct
    pwr_en = 0; cyc(5); pwr_en = 1; cyc(3);                                      // 2: no isolation at power-off
    iso = 1; cyc(2); pwr_en = 0; cyc(4); iso = 0; cyc(2); pwr_en = 1; cyc(3);    // 3: isolation released too early
    iso = 1; cyc(1); pwr_en = 0; cyc(3); pwr_en = 1; cyc(1); iso = 0; cyc(3);    // 4: correct, tight timing
    $display("checker reported %0d violation(s); the stimulus has 2", chk.errors);
    if (chk.errors == 2) $display("PASS: the checker found both violations and no false ones");
    else if (chk.errors < 2) $display("FAIL: the checker missed %0d violation(s)", 2 - chk.errors);
    else $display("FAIL: the checker reported %0d false violation(s)", chk.errors - 2);
    $finish;
  end
endmodule
"""
LABS.append(dict(
  id="lp-v5", title="Write a protocol checker", diff="Medium",
  problem="Simulators with UPF support come with built-in low-power assertions, but you should know what they check, and you will need your own for custom rules. Write a small checker that watches a power switch enable and an isolation enable and flags the two classic sequencing bugs. No UPF here: this is plain simulation of your checker against a stimulus with known bugs.",
  tasks=["Run: the empty checker reports nothing, but the stimulus contains two violations.",
         "Implement both rules in lp_checker.v by comparing each signal with its value one clock earlier.",
         "Run until the checker finds exactly the two violations: no misses, no false alarms."],
  learn="Turn sequencing rules into a cycle-based checker, and test the checker itself against known good and bad stimulus.",
  files={"lp_checker.v": CHK_STUB, "tb.v": CHK_TB}, order=["lp_checker.v", "tb.v"], readonly=["tb.v"],
  solution={"lp_checker.v": CHK_OK},
  actions=["sim"], pa=False, wave=["clk", "pwr_en", "iso", "chk.errors"],
  quiz=[dict(q="Why compare with the previous cycle's value instead of checking 'pwr_en == 0 && iso == 0' every cycle?", options=["It is shorter", "A level check fires on every cycle of a bad state and also on a legal state such as power-on before isolation release is due; the rules are about transitions", "Simulators require it", "To save power"], answer=1, explain="Both rules are about events (power falling, isolation falling). An edge-based check counts each violation once and does not flag legal states."),
        dict(q="Sequence 4 isolates only one cycle before power-off. Is that a violation?", options=["Yes, it needs two cycles", "No: isolation is enabled when power falls, which is what the rule requires", "Only in silicon", "Only if the clock is slow"], answer=1, explain="The rule is about order, not margin. Real projects may add a minimum-delay rule on top; that would be a third check.")],
))

GPU_DESIGN = """// GPU (switchable domain PD_GPU): reports 'done' every 8 cycles and an error now and then
module gpu (input wire clk, input wire rst_n, output wire done, output wire err);
  reg [4:0] t;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) t <= 0; else t <= t + 1;
  assign done = (t[2:0] == 3'd7);
  assign err  = (t == 5'd30);
endmodule
// Status block (always on): counts done and error events
module status (input wire clk, input wire rst_n,
               input wire done,   // lp: off_value=0
               input wire err,    // lp: off_value=0
               output reg [7:0] done_cnt, output reg [7:0] err_cnt);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin done_cnt <= 0; err_cnt <= 0; end
    else begin done_cnt <= done_cnt + done; err_cnt <= err_cnt + err; end
endmodule

module top (input wire clk, input wire rst_n, input wire sleep, output wire [7:0] done_cnt, output wire [7:0] err_cnt);
  wire done, err, gpu_pwr_en, gpu_iso, gpu_rst_n;
  pmu    u_pmu (.clk(clk), .rst_n(rst_n), .sleep(sleep), .cpu_pwr_en(gpu_pwr_en), .cpu_iso(gpu_iso),
                .cpu_rst_n(gpu_rst_n), .cpu_save(), .cpu_restore());
  gpu    u_gpu (.clk(clk), .rst_n(gpu_rst_n), .done(done), .err(err));
  status u_st  (.clk(clk), .rst_n(rst_n), .done(done), .err(err), .done_cnt(done_cnt), .err_cnt(err_cnt));
endmodule
"""
GPU_UPF_HEAD = UPF_BASE.replace("PD_CPU", "PD_GPU").replace("u_cpu", "u_gpu").replace("VDD_CPU", "VDD_GPU").replace("SW_CPU", "SW_GPU").replace("cpu_pwr_en", "gpu_pwr_en")
GPU_ISO_BAD = """
# ---- isolation: the GPU's outputs while it is off ----
set_isolation ISO_GPU -domain PD_GPU -applies_to outputs -elements {u_gpu/done} \\
  -clamp_value 0 -isolation_power_net VDD -location parent
set_isolation_control ISO_GPU -domain PD_GPU -isolation_signal gpu_iso -isolation_sense high
"""
GPU_TB = """// Testbench. Read-only.
module tb;
  reg clk, rst_n, sleep;
  wire [7:0] done_cnt, err_cnt;
  top dut (.clk(clk), .rst_n(rst_n), .sleep(sleep), .done_cnt(done_cnt), .err_cnt(err_cnt));
  initial clk = 0;
  always #5 clk = ~clk;
  initial begin
    $dumpfile("wave.vcd"); $dumpvars(0, tb);
    rst_n = 0; sleep = 0;
    #22  rst_n = 1;
    #400 sleep = 1;
    #250 sleep = 0;
    #400;
    $display("done_cnt = %0d, err_cnt = %0d", done_cnt, err_cnt);
    if (^done_cnt === 1'bx || ^err_cnt === 1'bx) $display("FAIL: a status counter is X");
    else if (done_cnt < 8) $display("FAIL: too few done events");
    else $display("PASS: both status counters are clean");
    $finish;
  end
endmodule
"""
LABS.append(dict(
  id="lp-v6", title="Debug an X in the waveform", diff="Medium",
  problem="A power-aware regression fails: one status counter goes X after the GPU's first sleep. The UPF has an isolation strategy, the PMU sequence is right, and the counter that you expect to break is fine. Find the X in the waveform, trace it back to the domain boundary, and fix the power intent.",
  tasks=["Run the simulation. In the waveform find which counter goes X and when.",
         "Trace it back: which GPU output feeds it, and does the isolation strategy cover that output? (Read -elements.)",
         "Fix design.upf and run until the testbench passes with no LP errors."],
  learn="Debug power-aware simulation failures from the waveform back to the UPF, and the risk of -elements lists that miss a signal.",
  files={"design.upf": GPU_UPF_HEAD + GPU_ISO_BAD, "design.v": GPU_DESIGN, "pmu.v": PMU_OK, "tb.v": GPU_TB},
  order=["design.upf", "design.v", "pmu.v", "tb.v"], readonly=["tb.v", "pmu.v"],
  solution={"design.upf": GPU_UPF_HEAD + GPU_ISO_BAD.replace("-elements {u_gpu/done}", "-elements {u_gpu/done u_gpu/err}")},
  actions=["sim", "check"], require=["sim"], wave=["clk", "sleep", "dut.gpu_iso", "dut.gpu_pwr_en", "dut.done", "dut.err", "done_cnt", "err_cnt"],
  quiz=[dict(q="Which fix also works and is safer for future outputs?", options=["Add a third strategy", "Drop -elements, so the strategy covers every output of PD_GPU", "Clamp to 1", "Remove the isolation control"], answer=1, explain="Without -elements, -applies_to outputs covers every output, including ones added later. Use -elements only when different signals need different clamps."),
        dict(q="Would the static check have caught this before simulation?", options=["No", "Yes: ISO_MISSING on u_gpu.err", "Only with a netlist", "Only with a PST"], answer=1, explain="Try the Low-power check action: it reports the uncovered crossing. Static first, then simulate.")],
))

DUO_DESIGN = """// CPU (PD_CPU) and DSP (PD_DSP) can each sleep on their own
module cpu (input wire clk, input wire rst_n, output wire irq);
  reg [3:0] cnt;
  always @(posedge clk or negedge rst_n) if (!rst_n) cnt <= 0; else cnt <= cnt + 1;
  assign irq = (cnt == 4'd15);
endmodule
module dsp (input wire clk, input wire rst_n, output wire frame);
  reg [2:0] cnt;
  always @(posedge clk or negedge rst_n) if (!rst_n) cnt <= 0; else cnt <= cnt + 1;
  assign frame = (cnt == 3'd7);
endmodule
""" + IRQC + """
module top (input wire clk, input wire rst_n, input wire sleep_cpu, input wire sleep_dsp,
            output wire [7:0] irq_count, output wire [7:0] frame_count);
  wire irq, frame, cpu_pwr_en, cpu_iso, cpu_rst_n, dsp_pwr_en, dsp_iso, dsp_rst_n;
  pmu      u_pmu_cpu (.clk(clk), .rst_n(rst_n), .sleep(sleep_cpu), .cpu_pwr_en(cpu_pwr_en), .cpu_iso(cpu_iso), .cpu_rst_n(cpu_rst_n), .cpu_save(), .cpu_restore());
  pmu      u_pmu_dsp (.clk(clk), .rst_n(rst_n), .sleep(sleep_dsp), .cpu_pwr_en(dsp_pwr_en), .cpu_iso(dsp_iso), .cpu_rst_n(dsp_rst_n), .cpu_save(), .cpu_restore());
  cpu      u_cpu (.clk(clk), .rst_n(cpu_rst_n), .irq(irq));
  dsp      u_dsp (.clk(clk), .rst_n(dsp_rst_n), .frame(frame));
  irq_ctrl u_irq (.clk(clk), .rst_n(rst_n), .irq(irq), .count(irq_count));
  irq_ctrl u_frm (.clk(clk), .rst_n(rst_n), .irq(frame), .count(frame_count));
endmodule
"""
DUO_UPF = """create_power_domain PD_TOP -include_scope
create_power_domain PD_CPU -elements {u_cpu}
create_power_domain PD_DSP -elements {u_dsp}
create_supply_net VDD
create_supply_net VDD_CPU
create_supply_net VDD_DSP
set_domain_supply_net PD_TOP -primary_power_net VDD     -primary_ground_net VSS
set_domain_supply_net PD_CPU -primary_power_net VDD_CPU -primary_ground_net VSS
set_domain_supply_net PD_DSP -primary_power_net VDD_DSP -primary_ground_net VSS
create_power_switch SW_CPU -domain PD_CPU -input_supply_port {in VDD} -output_supply_port {out VDD_CPU} \\
  -control_port {en cpu_pwr_en} -on_state {on in {en}}
create_power_switch SW_DSP -domain PD_DSP -input_supply_port {in VDD} -output_supply_port {out VDD_DSP} \\
  -control_port {en dsp_pwr_en} -on_state {on in {en}}
set_isolation ISO_CPU -domain PD_CPU -applies_to outputs -clamp_value 0 -isolation_power_net VDD -location parent
set_isolation_control ISO_CPU -domain PD_CPU -isolation_signal cpu_iso -isolation_sense high
set_isolation ISO_DSP -domain PD_DSP -applies_to outputs -clamp_value 0 -isolation_power_net VDD -location parent
set_isolation_control ISO_DSP -domain PD_DSP -isolation_signal dsp_iso -isolation_sense high
add_port_state VDD     -state {ON 1.0}
add_port_state VDD_CPU -state {ON 1.0} -state {OFF off}
add_port_state VDD_DSP -state {ON 1.0} -state {OFF off}
create_pst chip -supplies {VDD VDD_CPU VDD_DSP}
add_pst_state RUN     -pst chip -state {ON ON  ON}
add_pst_state CPU_OFF -pst chip -state {ON OFF ON}
add_pst_state DSP_OFF -pst chip -state {ON ON  OFF}
add_pst_state ALL_OFF -pst chip -state {ON OFF OFF}
"""
COV = """// Power-state coverage collector. Read-only.
// Bins: each PST state, plus the two "wake one domain while the other is off" transitions.
module lp_cov;
  integer run = 0, cpu_off = 0, dsp_off = 0, all_off = 0, cpu_wake_dsp_off = 0, dsp_wake_cpu_off = 0;
  wire c = tb.dut.cpu_pwr_en, d = tb.dut.dsp_pwr_en;
  always @(posedge tb.clk) begin
    if (c === 1'b1 && d === 1'b1) run = run + 1;
    if (c === 1'b0 && d === 1'b1) cpu_off = cpu_off + 1;
    if (c === 1'b1 && d === 1'b0) dsp_off = dsp_off + 1;
    if (c === 1'b0 && d === 1'b0) all_off = all_off + 1;
  end
  always @(posedge c) if (d === 1'b0 && $time > 30) cpu_wake_dsp_off = cpu_wake_dsp_off + 1;
  always @(posedge d) if (c === 1'b0 && $time > 30) dsp_wake_cpu_off = dsp_wake_cpu_off + 1;
  task report;
    integer miss;
    begin
      miss = 0;
      $display("Power-state coverage (cycles or events):");
      $display("  RUN %0d   CPU_OFF %0d   DSP_OFF %0d   ALL_OFF %0d", run, cpu_off, dsp_off, all_off);
      $display("  CPU wakes while DSP off: %0d   DSP wakes while CPU off: %0d", cpu_wake_dsp_off, dsp_wake_cpu_off);
      if (!run)              begin miss = miss + 1; $display("  hole: RUN never reached"); end
      if (!cpu_off)          begin miss = miss + 1; $display("  hole: CPU_OFF never reached"); end
      if (!dsp_off)          begin miss = miss + 1; $display("  hole: DSP_OFF never reached"); end
      if (!all_off)          begin miss = miss + 1; $display("  hole: ALL_OFF never reached"); end
      if (!cpu_wake_dsp_off) begin miss = miss + 1; $display("  hole: the CPU never woke up while the DSP was off"); end
      if (!dsp_wake_cpu_off) begin miss = miss + 1; $display("  hole: the DSP never woke up while the CPU was off"); end
      if (miss) $display("FAIL: %0d coverage hole(s)", miss);
      else $display("Coverage: all power states and transitions hit");
    end
  endtask
endmodule
"""
DUO_TB_HEAD = """// Testbench: drive sleep_cpu and sleep_dsp so that every power state and transition is covered.
module tb;
  reg clk, rst_n, sleep_cpu, sleep_dsp;
  wire [7:0] irq_count, frame_count;
  top dut (.clk(clk), .rst_n(rst_n), .sleep_cpu(sleep_cpu), .sleep_dsp(sleep_dsp), .irq_count(irq_count), .frame_count(frame_count));
  lp_cov cov ();
  initial clk = 0;
  always #5 clk = ~clk;
  initial begin
    $dumpfile("wave.vcd"); $dumpvars(0, tb);
    rst_n = 0; sleep_cpu = 0; sleep_dsp = 0;
    #22  rst_n = 1;
    #200 sleep_cpu = 1;      // CPU sleeps
    #200 sleep_cpu = 0;
    #200;
"""
DUO_TB_MID = """    // TODO: add stimulus for the missing power states and transitions
"""
DUO_TB_SOL = """    sleep_dsp = 1;           // DSP_OFF
    #200 sleep_cpu = 1;      // ALL_OFF
    #200 sleep_cpu = 0;      // CPU wakes while the DSP is off
    #200 sleep_cpu = 1;      // ALL_OFF again
    #200 sleep_dsp = 0;      // DSP wakes while the CPU is off
    #200 sleep_cpu = 0;      // RUN
    #200;
"""
DUO_TB_TAIL = """    cov.report;
    $display("irq_count = %0d, frame_count = %0d", irq_count, frame_count);
    if (^irq_count === 1'bx || ^frame_count === 1'bx) $display("FAIL: X reached an always-on counter");
    else $display("PASS: simulation finished cleanly");
    $finish;
  end
endmodule
"""
LABS.append(dict(
  id="lp-v7", title="Cover every power state", diff="Medium",
  problem="A power-aware test that passes proves little if it never visits the risky states. With two switchable domains there are four power states and several transitions, and bugs hide in the rare ones: waking one domain while the other is off. The coverage collector shows the holes; your job is stimulus that fills them.",
  tasks=["Run: the test passes its checks but the coverage report has holes, so the lab fails.",
         "Extend the stimulus in tb.v (sleep_cpu, sleep_dsp) to reach every PST state and both wake-up transitions.",
         "Run until coverage is complete and no LP errors appear."],
  learn="Power-state and transition coverage, and writing stimulus that closes it.",
  files={"tb.v": DUO_TB_HEAD + DUO_TB_MID + DUO_TB_TAIL, "design.upf": DUO_UPF, "design.v": DUO_DESIGN, "pmu.v": PMU_OK, "cov.v": COV},
  order=["tb.v", "design.upf", "design.v", "pmu.v", "cov.v"], readonly=["cov.v", "pmu.v", "design.v", "design.upf"],
  solution={"tb.v": DUO_TB_HEAD + DUO_TB_SOL + DUO_TB_TAIL},
  actions=["sim"], wave=["clk", "sleep_cpu", "sleep_dsp", "dut.cpu_pwr_en", "dut.dsp_pwr_en", "dut.cpu_iso", "dut.dsp_iso", "irq_count", "frame_count"],
  quiz=[dict(q="Why are the 'wake one while the other is off' transitions worth a coverage bin of their own?", options=["They are slow", "Shared logic (PMU, isolation of shared nets, in-rush on a shared rail) behaves differently when the other domain is off: a classic place for sequencing bugs", "They use more power", "The PST requires them"], answer=1, explain="States are visited by most tests; transitions between unusual states are where sequencers and isolation enables get it wrong."),
        dict(q="How many states does a PST with three switchable domains have at most?", options=["3", "6", "8", "9"], answer=2, explain="2^3 = 8 on/off combinations, before multiple voltage levels. Real PSTs list only the legal ones, and each needs coverage.")],
))

LABS.append(dict(
  id="lp-v8", title="Reset across power-up", diff="Medium",
  problem="After power-up a domain's flops hold random values (X in simulation) until something sets them. This PMU switches the power on and releases reset in the same cycle: reset is never active while the domain is powered, so the CPU's counter stays X. Then isolation is released and the X escapes.",
  tasks=["Run and find where the CPU's state goes X and never recovers.",
         "Change pmu.v so that reset is held while power comes up, and released only before isolation is released.",
         "Run until the testbench passes with no LP errors."],
  learn="Why a powered-up domain needs reset (or restore) before its outputs are trusted.",
  files={"pmu.v": PMU_V8_BAD, "design.upf": UPF_BASE + ISO, "design.v": DESIGN, "tb.v": TB_PLAIN},
  order=["pmu.v", "design.upf", "design.v", "tb.v"], readonly=["tb.v"],
  solution={"pmu.v": PMU_OK},
  actions=["sim"], wave=WAVE + ["dut.u_cpu.cnt"],
  quiz=[dict(q="Reset was low during the whole power-off period in the buggy PMU. Why didn't that reset the CPU?", options=["Reset is synchronous", "While the domain is off its flops are unpowered; reset must be active after power is back for the flops to take the value", "The clock was stopped", "It did"], answer=1, explain="An unpowered flop cannot be reset. What counts is reset being active (with a clock edge or an asynchronous assert) while the supply is valid."),
        dict(q="Why does power-aware simulation show the CPU stuck at X, while a plain RTL simulation would look fine?", options=["Plain simulation is wrong", "Plain RTL simulation never corrupts state on power-off, so the counter simply keeps its value", "Icarus bug", "Because of isolation"], answer=1, explain="Without the power intent the simulator does not know the CPU lost power, so it hides this bug completely.")],
))
