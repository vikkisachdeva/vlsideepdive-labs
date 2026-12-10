# Track D: power-saving techniques, measured with a toggle-based power estimate from simulation.
TRACK = ("lp-tech", "Power-saving techniques", "Cut dynamic power and leakage with clock gating, data gating, operand isolation, bus encoding, glitch reduction, clock slowing and multi-Vt, and measure the saving.")

ICG = """// Integrated clock gate (library cell, read-only). Latch + AND: gclk pulses only on
// cycles where en was 1 while clk was low, so gclk never glitches.
// The power model charges the ICG 2 units per clock edge, about the cost of two flops.
module icg (input wire clk, input wire en, output wire gclk);   // lp: icg
  reg en_l;
  always @(clk or en) if (!clk) en_l = en;     // transparent while clk is low
  assign gclk = clk & en_l;
endmodule
"""
POWER_NOTE = "Power model: each flop costs 1 unit per clock edge it receives; each signal transition costs 0.5 x its wire load (cap); an ICG costs 2 per edge. Shown as uW."

LABS = []

def tbwrap(decl, inst, body, cycles, check, period=5):
    return f"""// Testbench (read-only): random stimulus, checks the function, writes the waveform for the power estimate.
module tb;
  reg clk = 0, rst_n = 0;
{decl}
  integer errors = 0, n = 0, cyc = 0;
  always #{period} clk = ~clk;
{inst}
{body}
  initial begin
    $dumpfile("wave.vcd"); $dumpvars(0, tb);
    #{period * 4 + 2} rst_n = 1;
    repeat ({cycles}) @(negedge clk) cyc = cyc + 1;
{check}
    $finish;
  end
endmodule
"""

# ---------------------------------------------------------------------------------- g1 data gating
G1_HEAD = """// Trace pipeline: 8 stages of 16-bit samples on their way to a trace RAM.
// Only samples with valid = 1 are stored at the end; about 1 in 8 cycles is valid.
module trace (input wire clk, input wire rst_n, input wire valid, input wire [15:0] din,
              output wire [15:0] dout, output wire vout);
  reg [15:0] s0, s1, s2, s3, s4, s5, s6, s7;   // lp: cap=4   long wires along the pipeline
  reg [7:0]  v;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin s0 <= 0; s1 <= 0; s2 <= 0; s3 <= 0; s4 <= 0; s5 <= 0; s6 <= 0; s7 <= 0; v <= 0; end
    else begin
"""
G1_TAIL = """      s1 <= s0; s2 <= s1; s3 <= s2; s4 <= s3; s5 <= s4; s6 <= s5; s7 <= s6;
      v  <= {v[6:0], valid};
    end
  assign dout = s7;
  assign vout = v[7];
endmodule

module top (input wire clk, input wire rst_n, input wire valid, input wire [15:0] din, output wire [15:0] dout, output wire vout);
  trace u_tr (.clk(clk), .rst_n(rst_n), .valid(valid), .din(din), .dout(dout), .vout(vout));
endmodule
"""
G1_BAD = G1_HEAD + "      s0 <= din;                    // every cycle, valid or not\n" + G1_TAIL
G1_OK = G1_HEAD + "      if (valid) s0 <= din;         // hold the last valid sample: nothing downstream toggles\n" + G1_TAIL
G1_TB = tbwrap("""  reg valid = 0; reg [15:0] din = 0;
  wire [15:0] dout; wire vout;
  reg [15:0] exp [0:1023]; integer wr = 0, rd = 0;""",
 "  top dut (.clk(clk), .rst_n(rst_n), .valid(valid), .din(din), .dout(dout), .vout(vout));",
 """  always @(negedge clk) begin valid = (($random & 7) == 0); din = $random; end
  always @(posedge clk) if (rst_n) begin
    if (vout) begin if (dout !== exp[rd]) errors = errors + 1; rd = rd + 1; end
    if (valid) begin exp[wr] = din; wr = wr + 1; end
  end""", 600,
 """    $display("%0d valid samples checked, %0d errors", rd, errors);
    if (errors || rd < 20) $display("FAIL: the trace pipeline lost or changed valid samples");
    else $display("PASS: every valid sample arrived intact");""")
LABS.append(dict(
  id="lp-g1", title="Data gating: stop useless toggles", diff="Easy",
  problem="Dynamic power is switching: every 0-to-1 or 1-to-0 transition charges or discharges a wire. This trace pipeline loads a new sample every cycle, valid or not, and the garbage ripples through all eight stages. Only one sample in eight matters. Stop the useless data from toggling.",
  tasks=["Run Simulate + power estimate and note the clock and data parts of the power.",
         "Change the first stage so it only loads din when valid is 1.",
         "Run again: the testbench must still pass, and power must drop to the target."],
  learn="Data gating with enables, and the split of dynamic power into clock power and data power. " + POWER_NOTE,
  files={"design.v": G1_BAD, "tb.v": G1_TB}, order=["design.v", "tb.v"], readonly=["tb.v"],
  solution={"design.v": G1_OK},
  actions=["power"], power=dict(target=75), wave=["clk", "valid", "din", "dut.u_tr.s0", "dut.u_tr.s7", "vout"],
  quiz=[dict(q="Why does the saving come from data power and not from clock power?", options=["It comes from both", "Every flop still receives every clock edge; only the values stop changing", "The clock stops", "Flops use no clock power"], answer=1, explain="An enable (mux-hold) keeps the value, but the flop's clock pin still toggles every cycle. Cutting clock power needs clock gating: the next lab."),
        dict(q="Why does holding only the first stage quiet the whole pipeline?", options=["It doesn't", "Each later stage copies the stage before it; if that value does not change, neither does the copy", "The clock is gated", "The cap is lower"], answer=1, explain="Gate data at the source and every downstream copy goes quiet for free.")],
))

# ---------------------------------------------------------------------------------- g2 clock gating
G2_BAD = """// Configuration register bank: 4 x 32-bit registers, written rarely, read every cycle.
module regbank (input wire clk, input wire rst_n,
                input wire we, input wire [1:0] waddr, input wire [31:0] wdata,
                input wire [1:0] raddr, output wire [31:0] rdata);
  reg [31:0] r0, r1, r2, r3;
  always @(posedge clk or negedge rst_n) if (!rst_n) r0 <= 0; else if (we && waddr == 2'd0) r0 <= wdata;
  always @(posedge clk or negedge rst_n) if (!rst_n) r1 <= 0; else if (we && waddr == 2'd1) r1 <= wdata;
  always @(posedge clk or negedge rst_n) if (!rst_n) r2 <= 0; else if (we && waddr == 2'd2) r2 <= wdata;
  always @(posedge clk or negedge rst_n) if (!rst_n) r3 <= 0; else if (we && waddr == 2'd3) r3 <= wdata;
  assign rdata = (raddr == 2'd0) ? r0 : (raddr == 2'd1) ? r1 : (raddr == 2'd2) ? r2 : r3;
endmodule

module top (input wire clk, input wire rst_n, input wire we, input wire [1:0] waddr, input wire [31:0] wdata,
            input wire [1:0] raddr, output wire [31:0] rdata);
  regbank u_rb (.clk(clk), .rst_n(rst_n), .we(we), .waddr(waddr), .wdata(wdata), .raddr(raddr), .rdata(rdata));
endmodule
"""
G2_OK = G2_BAD.replace("""  always @(posedge clk or negedge rst_n) if (!rst_n) r0 <= 0; else if (we && waddr == 2'd0) r0 <= wdata;
  always @(posedge clk or negedge rst_n) if (!rst_n) r1 <= 0; else if (we && waddr == 2'd1) r1 <= wdata;
  always @(posedge clk or negedge rst_n) if (!rst_n) r2 <= 0; else if (we && waddr == 2'd2) r2 <= wdata;
  always @(posedge clk or negedge rst_n) if (!rst_n) r3 <= 0; else if (we && waddr == 2'd3) r3 <= wdata;
""", """  // one clock gate per register: its flops see a clock edge only when it is written
  wire gclk0, gclk1, gclk2, gclk3;
  icg u_cg0 (.clk(clk), .en(we && waddr == 2'd0), .gclk(gclk0));
  icg u_cg1 (.clk(clk), .en(we && waddr == 2'd1), .gclk(gclk1));
  icg u_cg2 (.clk(clk), .en(we && waddr == 2'd2), .gclk(gclk2));
  icg u_cg3 (.clk(clk), .en(we && waddr == 2'd3), .gclk(gclk3));
  always @(posedge gclk0 or negedge rst_n) if (!rst_n) r0 <= 0; else r0 <= wdata;
  always @(posedge gclk1 or negedge rst_n) if (!rst_n) r1 <= 0; else r1 <= wdata;
  always @(posedge gclk2 or negedge rst_n) if (!rst_n) r2 <= 0; else r2 <= wdata;
  always @(posedge gclk3 or negedge rst_n) if (!rst_n) r3 <= 0; else r3 <= wdata;
""")
G2_TB = tbwrap("""  reg we = 0; reg [1:0] waddr = 0, raddr = 0; reg [31:0] wdata = 0;
  wire [31:0] rdata;
  reg [31:0] m [0:3]; initial begin m[0] = 0; m[1] = 0; m[2] = 0; m[3] = 0; end""",
 "  top dut (.clk(clk), .rst_n(rst_n), .we(we), .waddr(waddr), .wdata(wdata), .raddr(raddr), .rdata(rdata));",
 """  always @(negedge clk) begin we = rst_n && (($random & 15) == 0); waddr = $random; wdata = $random; raddr = $random; end
  always @(posedge clk) if (rst_n) begin
    n = n + 1; if (rdata !== m[raddr]) errors = errors + 1;
    if (we) m[waddr] = wdata;
  end""", 600,
 """    $display("%0d reads checked, %0d errors", n, errors);
    if (errors) $display("FAIL: register bank read back wrong data");
    else $display("PASS: register bank reads back what was written");""")
LABS.append(dict(
  id="lp-g2", title="Clock gating with ICG cells", diff="Easy",
  problem="In the register bank the enable keeps each register's value, but all 128 flops still receive every clock edge, and a flop's clock pin plus its local clock tree is where much of a design's dynamic power goes. Writes happen about one cycle in sixteen. Gate the clock: each register's flops should see an edge only when that register is written.",
  tasks=["Run Simulate + power estimate: almost all of the power is clock power.",
         "Use the icg cell (icg.v) to make a gated clock per register, enabled by its write condition, and clock the register from it.",
         "Run until the testbench passes and power is at the target."],
  learn="Clock gating with latch-based integrated clock gates, and why the enable condition moves from the data path to the clock. " + POWER_NOTE,
  files={"design.v": G2_BAD, "icg.v": ICG, "tb.v": G2_TB}, order=["design.v", "icg.v", "tb.v"], readonly=["icg.v", "tb.v"],
  solution={"design.v": G2_OK},
  actions=["power"], power=dict(target=30), wave=["clk", "we", "waddr", "dut.u_rb.gclk0", "dut.u_rb.r0", "rdata"],
  quiz=[dict(q="Why is a latch used inside the ICG instead of a plain AND of clk and en?", options=["To save area", "en can change while clk is high; the latch freezes it during the high phase so gclk cannot glitch or get a short pulse", "To add retention", "To make it faster"], answer=1, explain="The latch is transparent only while clk is low, so the enable is stable for the whole high phase."),
        dict(q="Synthesis tools insert ICGs automatically. What RTL pattern do they look for?", options=["Any always block", "A register bank whose flops load under a common enable (if (en) q <= d)", "Only reset logic", "Gray counters"], answer=1, explain="Automatic clock gating turns the enable of a group of flops into an ICG, usually above a minimum width (often 3 to 8 bits) so the ICG pays for itself.")],
))

# ---------------------------------------------------------------------------------- g4 where gating pays
G4_BAD = """// Controller: a 2-bit mode register (written about every other cycle) and a 32-bit
// accumulator (updated about one cycle in eight).
module ctrl (input wire clk, input wire rst_n,
             input wire mode_we, input wire [1:0] mode_in,
             input wire acc_en,  input wire [31:0] acc_in,
             output reg [1:0] mode, output reg [31:0] acc);
  wire gclk_m;
  icg u_cg_mode (.clk(clk), .en(mode_we), .gclk(gclk_m));
  always @(posedge gclk_m or negedge rst_n) if (!rst_n) mode <= 0; else mode <= mode_in;

  always @(posedge clk or negedge rst_n) if (!rst_n) acc <= 0; else if (acc_en) acc <= acc + acc_in;
endmodule

module top (input wire clk, input wire rst_n, input wire mode_we, input wire [1:0] mode_in, input wire acc_en, input wire [31:0] acc_in,
            output wire [1:0] mode, output wire [31:0] acc);
  ctrl u_c (.clk(clk), .rst_n(rst_n), .mode_we(mode_we), .mode_in(mode_in), .acc_en(acc_en), .acc_in(acc_in), .mode(mode), .acc(acc));
endmodule
"""
G4_OK = G4_BAD.replace("""  wire gclk_m;
  icg u_cg_mode (.clk(clk), .en(mode_we), .gclk(gclk_m));
  always @(posedge gclk_m or negedge rst_n) if (!rst_n) mode <= 0; else mode <= mode_in;

  always @(posedge clk or negedge rst_n) if (!rst_n) acc <= 0; else if (acc_en) acc <= acc + acc_in;""",
"""  // 2 bits written every other cycle: an ICG costs more than it saves, keep a plain enable
  always @(posedge clk or negedge rst_n) if (!rst_n) mode <= 0; else if (mode_we) mode <= mode_in;

  // 32 bits updated one cycle in eight: this is where a clock gate pays
  wire gclk_a;
  icg u_cg_acc (.clk(clk), .en(acc_en), .gclk(gclk_a));
  always @(posedge gclk_a or negedge rst_n) if (!rst_n) acc <= 0; else acc <= acc + acc_in;""")
G4_TB = tbwrap("""  reg mode_we = 0, acc_en = 0; reg [1:0] mode_in = 0; reg [31:0] acc_in = 0;
  wire [1:0] mode; wire [31:0] acc;
  reg [1:0] m_mode = 0; reg [31:0] m_acc = 0;""",
 "  top dut (.clk(clk), .rst_n(rst_n), .mode_we(mode_we), .mode_in(mode_in), .acc_en(acc_en), .acc_in(acc_in), .mode(mode), .acc(acc));",
 """  always @(negedge clk) begin mode_we = rst_n && $random; mode_in = $random; acc_en = rst_n && (($random & 7) == 0); acc_in = $random; end
  always @(posedge clk) if (rst_n) begin
    n = n + 1; if (mode !== m_mode || acc !== m_acc) errors = errors + 1;
    if (mode_we) m_mode = mode_in; if (acc_en) m_acc = m_acc + acc_in;
  end""", 600,
 """    $display("%0d cycles checked, %0d errors", n, errors);
    if (errors) $display("FAIL: mode or accumulator is wrong");
    else $display("PASS: mode and accumulator are correct");""")
LABS.append(dict(
  id="lp-g4", title="Where clock gating pays", diff="Medium",
  problem="A clock gate is a cell with its own power, area and timing cost. Someone gated the 2-bit mode register, which is written almost every other cycle, and left the 32-bit accumulator, idle seven cycles in eight, on the free-running clock. Move the clock gate to where it saves power.",
  tasks=["Run the power estimate and compare the clock power of mode and acc.",
         "Remove the ICG on mode (use a plain enable) and put one on the accumulator.",
         "Run until the testbench passes and the power target is met."],
  learn="When an ICG pays for itself: register width times idle fraction against the gate's own cost. " + POWER_NOTE,
  files={"design.v": G4_BAD, "icg.v": ICG, "tb.v": G4_TB}, order=["design.v", "icg.v", "tb.v"], readonly=["icg.v", "tb.v"],
  solution={"design.v": G4_OK},
  actions=["power"], power=dict(target=60), wave=["clk", "mode_we", "acc_en", "dut.u_c.gclk_m", "mode", "acc"],
  quiz=[dict(q="A 2-bit register written 50% of the time saves about how much clock power with an ICG here?", options=["2 units per cycle", "About 1 unit per cycle, while the ICG itself costs 2: a net loss", "Nothing", "32 units"], answer=1, explain="Saved: 2 bits x 50% idle = 1 unit per cycle. Cost: the ICG's 2 units per cycle. Gating narrow or busy registers wastes power."),
        dict(q="Besides power, what does every ICG add?", options=["Nothing", "Clock skew and an enable timing path that must arrive before the clock edge (setup to the ICG latch)", "Leakage only", "A reset"], answer=1, explain="ICGs sit in the clock tree; their enable paths are often among the critical paths, and clock tree synthesis must balance gated and ungated branches.")],
))

# ---------------------------------------------------------------------------------- g5 operand isolation
G5_BAD = """// Multiply unit. Operands a and b come from a shared bus and change every cycle,
// but the product is only used when mul_en = 1 (about one cycle in eight).
module mul_unit (input wire clk, input wire rst_n, input wire mul_en,
                 input wire [15:0] a, input wire [15:0] b, output reg [31:0] result);
  wire [31:0] prod;   // lp: cap=8   a big multiplier: every operand change ripples through it
  assign prod = a * b;
  always @(posedge clk or negedge rst_n) if (!rst_n) result <= 0; else if (mul_en) result <= prod;
endmodule

module top (input wire clk, input wire rst_n, input wire mul_en, input wire [15:0] a, input wire [15:0] b, output wire [31:0] result);
  mul_unit u_mul (.clk(clk), .rst_n(rst_n), .mul_en(mul_en), .a(a), .b(b), .result(result));
endmodule
"""
G5_OK = G5_BAD.replace("""  wire [31:0] prod;   // lp: cap=8   a big multiplier: every operand change ripples through it
  assign prod = a * b;""", """  // operand isolation: the multiplier sees new operands only when its result is used
  wire [15:0] a_iso = mul_en ? a : 16'd0;
  wire [15:0] b_iso = mul_en ? b : 16'd0;
  wire [31:0] prod;   // lp: cap=8   a big multiplier: every operand change ripples through it
  assign prod = a_iso * b_iso;""")
G5_TB = tbwrap("""  reg mul_en = 0; reg [15:0] a = 0, b = 0;
  wire [31:0] result; reg [31:0] m = 0;""",
 "  top dut (.clk(clk), .rst_n(rst_n), .mul_en(mul_en), .a(a), .b(b), .result(result));",
 """  always @(negedge clk) begin mul_en = rst_n && (($random & 7) == 0); a = $random; b = $random; end
  always @(posedge clk) if (rst_n) begin
    n = n + 1; if (result !== m) errors = errors + 1;
    if (mul_en) m = a * b;
  end""", 600,
 """    $display("%0d cycles checked, %0d errors", n, errors);
    if (errors) $display("FAIL: wrong product");
    else $display("PASS: every product is correct");""")
LABS.append(dict(
  id="lp-g5", title="Operand isolation", diff="Easy",
  problem="Clock gating stops flops, but combinational logic still switches whenever its inputs change. This multiplier's operands come from a busy shared bus, so the whole multiplier array toggles every cycle while its result is used one cycle in eight. Hold its inputs still when the result is not needed.",
  tasks=["Run the power estimate: most of the power is in prod, the multiplier output.",
         "Gate the operands with mul_en (AND gates or a mux to a constant) before the multiplier.",
         "Run until the testbench passes and the power target is met."],
  learn="Operand isolation for wide arithmetic, and its cost: extra gates and delay on the operand path. " + POWER_NOTE,
  files={"design.v": G5_BAD, "tb.v": G5_TB}, order=["design.v", "tb.v"], readonly=["tb.v"],
  solution={"design.v": G5_OK},
  actions=["power"], power=dict(target=60), wave=["clk", "mul_en", "a", "b", "dut.u_mul.prod", "result"],
  quiz=[dict(q="Gating the operands to 0 still causes toggles when mul_en goes on and off. Which alternative avoids even those?", options=["None", "Latch or hold the operands at their last used value instead of forcing 0", "Gating the clock", "A Gray code"], answer=1, explain="Holding the last value means no change at all while disabled. It costs latches/flops instead of AND gates; the right choice depends on how often the unit is used."),
        dict(q="What can operand isolation break if added carelessly?", options=["Nothing", "Timing: the gate sits on the operand path; and function, if the enable is not exactly when the result is used", "Reset", "Isolation cells"], answer=1, explain="The enable must be valid early enough and true on every cycle the result is consumed.")],
))

# ---------------------------------------------------------------------------------- g6 bus encoding
G6_BAD = """// A counter streams addresses to a block on the far side of the die over a long bus.
module sender (input wire clk, input wire rst_n, output wire [7:0] bus);
  reg [7:0] cnt;
  always @(posedge clk or negedge rst_n) if (!rst_n) cnt <= 0; else cnt <= cnt + 1;
  assign bus = cnt;                                   // binary on the wires
endmodule
module receiver (input wire [7:0] bus, output reg [7:0] addr);
  always @(*) addr = bus;
endmodule

module top (input wire clk, input wire rst_n, output wire [7:0] addr);
  wire [7:0] bus;   // lp: cap=32   long global wires
  sender   u_tx (.clk(clk), .rst_n(rst_n), .bus(bus));
  receiver u_rx (.bus(bus), .addr(addr));
endmodule
"""
G6_OK = G6_BAD.replace("  assign bus = cnt;                                   // binary on the wires",
                       "  assign bus = cnt ^ (cnt >> 1);                      // Gray code: one bit changes per step").replace(
"""module receiver (input wire [7:0] bus, output reg [7:0] addr);
  always @(*) addr = bus;
endmodule""", """module receiver (input wire [7:0] bus, output reg [7:0] addr);
  integer i;
  always @(*) begin                                   // Gray back to binary
    addr[7] = bus[7];
    for (i = 6; i >= 0; i = i - 1) addr[i] = addr[i + 1] ^ bus[i];
  end
endmodule""")
G6_TB = tbwrap("""  wire [7:0] addr; reg [7:0] m = 0;""",
 "  top dut (.clk(clk), .rst_n(rst_n), .addr(addr));",
 """  always @(posedge clk) if (rst_n) begin
    n = n + 1; if (addr !== m) errors = errors + 1;
    m = m + 1;
  end""", 600,
 """    $display("%0d addresses checked, %0d errors", n, errors);
    if (errors) $display("FAIL: the receiver sees the wrong address");
    else $display("PASS: the receiver sees every address in order");""")
LABS.append(dict(
  id="lp-g6", title="Bus encoding: Gray code", diff="Medium",
  problem="Long global wires have far more capacitance than local logic, so the number of bits that flip on them matters. A binary counter flips about two bits per step on average, and all of them at a wrap. In Gray code exactly one bit changes per step. Encode the address bus and decode it at the receiver.",
  tasks=["Run the power estimate and look at the bus toggles.",
         "Send Gray code (cnt ^ (cnt >> 1)) and convert back to binary in the receiver.",
         "Run until the testbench passes and the power target is met."],
  learn="Low-power bus encoding for sequential addresses, and where it pays: high-capacitance, highly correlated buses. " + POWER_NOTE,
  files={"design.v": G6_BAD, "tb.v": G6_TB}, order=["design.v", "tb.v"], readonly=["tb.v"],
  solution={"design.v": G6_OK},
  actions=["power"], power=dict(target=70), wave=["clk", "dut.bus", "addr"],
  quiz=[dict(q="Would Gray coding help a bus that carries random data?", options=["Yes, always", "No: it only helps when consecutive values are close (counters, addresses); random data still flips about half its bits", "Only for wide buses", "Only at low voltage"], answer=1, explain="For random data, bus-invert coding (send the inverted value plus a flag when more than half the bits would flip) is the classic trick."),
        dict(q="Why is Gray code also used for FIFO pointers crossing clock domains?", options=["Power", "Only one bit changes per step, so a pointer sampled mid-change is off by at most one, never garbage", "Speed", "Area"], answer=1, explain="Same property, different benefit: safe synchronization of multi-bit counters.")],
))

# ---------------------------------------------------------------------------------- g7 multi-Vt + bank gating (PPA)
G7 = dict(paths=[dict(name="alu", delay=0.90, leak=2.0), dict(name="decode", delay=0.60, leak=1.5), dict(name="lsu", delay=0.85, leak=1.8),
                 dict(name="ctrl", delay=0.40, leak=1.0), dict(name="debug", delay=0.30, leak=0.8)],
          flavours={"lvt": dict(delay=0.85, leak=4.0), "svt": dict(delay=1.0, leak=1.0), "hvt": dict(delay=1.25, leak=0.25)},
          period=1.0, banks=8, banksNeeded=3, bankLeak=0.5, target=6.2)
G7_START = """# Leakage recovery: threshold-voltage flavour per logic group, and memory banks powered.
#   lvt: delay x0.85, leakage x4      svt: x1.0, x1.0      hvt: delay x1.25, leakage x0.25
#
#   group   delay with svt (ns)   leakage with svt (mW)
#   alu     0.90                  2.0
#   decode  0.60                  1.5
#   lsu     0.85                  1.8
#   ctrl    0.40                  1.0
#   debug   0.30                  0.8
#
# Clock period 1.0 ns. The memory has 8 banks (0.5 mW leakage each); the application needs 3.
# Goals: every group meets timing, total leakage <= 6.2 mW.

[vt]
alu    = lvt
decode = lvt
lsu    = lvt
ctrl   = lvt
debug  = lvt

[memory]
banks_on = 8
"""
G7_SOL = G7_START.split("[vt]")[0] + """[vt]
alu    = svt
decode = hvt
lsu    = svt
ctrl   = hvt
debug  = hvt

[memory]
banks_on = 3
"""
LABS.append(dict(
  id="lp-g7", title="Multi-Vt and memory bank gating", diff="Medium",
  problem="Leakage does not care about activity: it burns whenever the supply is on. Two everyday ways to cut it: use slow, low-leakage high-Vt cells wherever timing has slack, and switch off memory banks the application does not use. This design was built all low-Vt to close timing quickly.",
  tasks=["Evaluate: timing is met with lots of slack, leakage is far over budget.",
         "Give each group the highest-Vt flavour that still meets the 1.0 ns period.",
         "Power only the memory banks that are needed, and meet the leakage goal."],
  learn="Multi-Vt cell assignment as a leakage-versus-timing trade-off, and gating unused memory banks.",
  files={"leakage.cfg": G7_START}, order=["leakage.cfg"],
  solution={"leakage.cfg": G7_SOL},
  actions=["ppa"], ppa=dict(model="vt", data=G7),
  quiz=[dict(q="Why can't lsu use hvt?", options=["It can", "0.85 x 1.25 = 1.06 ns, over the 1.0 ns period", "It has no leakage", "Memory"], answer=1, explain="High-Vt is slower; only paths with enough slack can take it. Tools do this per cell, swapping on paths with positive slack."),
        dict(q="Leakage also rises steeply with what?", options=["Clock frequency", "Temperature: leakage can grow several times from 25 C to 100 C", "Activity", "Bus width"], answer=1, explain="Subthreshold leakage grows roughly exponentially with temperature, which is why leakage is signed off at the hot corner.")],
))

# ---------------------------------------------------------------------------------- g8 glitches
G8_HEAD = """// 16-bit parity of a registered word. Each XOR gate has 1 time unit of delay, so signals
// that arrive at different times make the outputs of later gates flip several times (glitches).
module parity (input wire clk, input wire rst_n, input wire [15:0] d, output reg p);
  reg [15:0] q;
"""
G8_CHAIN = """  wire c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, c11, c12, c13, c14, c15;
  assign #1 c1  = q[0]  ^ q[1];
  assign #1 c2  = c1    ^ q[2];
  assign #1 c3  = c2    ^ q[3];
  assign #1 c4  = c3    ^ q[4];
  assign #1 c5  = c4    ^ q[5];
  assign #1 c6  = c5    ^ q[6];
  assign #1 c7  = c6    ^ q[7];
  assign #1 c8  = c7    ^ q[8];
  assign #1 c9  = c8    ^ q[9];
  assign #1 c10 = c9    ^ q[10];
  assign #1 c11 = c10   ^ q[11];
  assign #1 c12 = c11   ^ q[12];
  assign #1 c13 = c12   ^ q[13];
  assign #1 c14 = c13   ^ q[14];
  assign #1 c15 = c14   ^ q[15];          // 15 gates deep
"""
G8_TREE = """  wire c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, c11, c12, c13, c14, c15;
  assign #1 c1  = q[0]  ^ q[1];           // level 1: pairs
  assign #1 c2  = q[2]  ^ q[3];
  assign #1 c3  = q[4]  ^ q[5];
  assign #1 c4  = q[6]  ^ q[7];
  assign #1 c5  = q[8]  ^ q[9];
  assign #1 c6  = q[10] ^ q[11];
  assign #1 c7  = q[12] ^ q[13];
  assign #1 c8  = q[14] ^ q[15];
  assign #1 c9  = c1 ^ c2;                // level 2
  assign #1 c10 = c3 ^ c4;
  assign #1 c11 = c5 ^ c6;
  assign #1 c12 = c7 ^ c8;
  assign #1 c13 = c9 ^ c10;               // level 3
  assign #1 c14 = c11 ^ c12;
  assign #1 c15 = c13 ^ c14;              // level 4: balanced, 4 gates deep
"""
G8_TAIL = """  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin q <= 0; p <= 0; end
    else begin q <= d; p <= c15; end
endmodule

module top (input wire clk, input wire rst_n, input wire [15:0] d, output wire p);
  parity u_par (.clk(clk), .rst_n(rst_n), .d(d), .p(p));
endmodule
"""
G8_TB = tbwrap("""  reg [15:0] d = 0; wire p; reg [15:0] h1 = 0, h2 = 0;""",
 "  top dut (.clk(clk), .rst_n(rst_n), .d(d), .p(p));",
 """  always @(negedge clk) d = $random;
  always @(posedge clk) if (rst_n) begin
    n = n + 1; if (n > 3 && p !== ^h2) errors = errors + 1;
    h2 = h1; h1 = d;
  end""", 400,
 """    $display("%0d parity values checked, %0d errors", n, errors);
    if (errors) $display("FAIL: wrong parity");
    else $display("PASS: parity is correct");""", period=20)
LABS.append(dict(
  id="lp-g8", title="Glitch power: balance the logic", diff="Medium",
  problem="A gate's output can switch several times in one cycle before it settles, when its inputs arrive at different times. These glitches burn real power and grow with logic depth. The parity here is a 15-gate chain: later gates see changes trickling in one after another. Same function, different structure: make it a balanced tree.",
  tasks=["Run the power estimate and zoom into the waveform: c15 flips many times per cycle.",
         "Restructure the XORs as a balanced tree (pairs, then pairs of pairs).",
         "Run until the testbench passes and the power target is met."],
  learn="Glitch (spurious transition) power, and how balanced paths and lower logic depth reduce it. " + POWER_NOTE,
  files={"design.v": G8_HEAD + G8_CHAIN + G8_TAIL, "tb.v": G8_TB}, order=["design.v", "tb.v"], readonly=["tb.v"],
  solution={"design.v": G8_HEAD + G8_TREE + G8_TAIL},
  actions=["power"], power=dict(target=70), wave=["clk", "dut.u_par.q", "dut.u_par.c1", "dut.u_par.c8", "dut.u_par.c15", "p"],
  quiz=[dict(q="Why do glitches matter more in datapaths like adders and multipliers?", options=["They don't", "Deep, unbalanced carry paths make outputs change many times per cycle; glitch power can rival the useful switching", "They have no clock", "Only in FPGAs"], answer=1, explain="Array multipliers are the textbook case: deep paths with many reconvergent signals."),
        dict(q="Besides balancing, what else cuts glitch propagation?", options=["Nothing", "Pipelining (flops stop glitches from travelling further) and gating late-arriving signals", "Gray code", "More level shifters"], answer=1, explain="A flop only takes the settled value, so a pipeline stage stops glitches from spreading into the next logic cone.")],
))

# ---------------------------------------------------------------------------------- g9 slow clock in idle
G9_BAD = """// Sensor hub filter. Active mode: a new sample every cycle. Idle mode (most of the time):
// only every 8th sample is used, so the filter advances on 'tick'.
module hub (input wire clk, input wire rst_n, input wire idle, input wire [15:0] sample,
            output reg [31:0] acc);
  reg [2:0] div;
  always @(posedge clk or negedge rst_n) if (!rst_n) div <= 0; else div <= div + 1;
  wire tick = (div == 3'd7);
  reg [15:0] s1, s2;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin s1 <= 0; s2 <= 0; acc <= 0; end
    else if (!idle || tick) begin s1 <= sample; s2 <= s1; acc <= acc + s1 + s2; end
endmodule

module top (input wire clk, input wire rst_n, input wire idle, input wire [15:0] sample, output wire [31:0] acc);
  hub u_hub (.clk(clk), .rst_n(rst_n), .idle(idle), .sample(sample), .acc(acc));
endmodule
"""
G9_OK = G9_BAD.replace("""  reg [15:0] s1, s2;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin s1 <= 0; s2 <= 0; acc <= 0; end
    else if (!idle || tick) begin s1 <= sample; s2 <= s1; acc <= acc + s1 + s2; end""",
"""  // in idle the filter gets one clock edge in eight: an effective clk/8 without a new clock domain
  wire fclk;
  icg u_cg (.clk(clk), .en(!idle || tick), .gclk(fclk));
  reg [15:0] s1, s2;
  always @(posedge fclk or negedge rst_n)
    if (!rst_n) begin s1 <= 0; s2 <= 0; acc <= 0; end
    else begin s1 <= sample; s2 <= s1; acc <= acc + s1 + s2; end""")
G9_TB = tbwrap("""  reg idle = 0; reg [15:0] sample = 0; wire [31:0] acc;
  reg [2:0] mdiv = 0; reg [15:0] m1 = 0, m2 = 0; reg [31:0] macc = 0;""",
 "  top dut (.clk(clk), .rst_n(rst_n), .idle(idle), .sample(sample), .acc(acc));",
 """  always @(negedge clk) begin idle = !(cyc % 200 < 20); sample = sample + 3; end   // active 10% of the time
  always @(posedge clk) if (rst_n) begin
    n = n + 1; if (acc !== macc) errors = errors + 1;
    if (!idle || mdiv == 3'd7) begin macc = macc + m1 + m2; m2 = m1; m1 = sample; end
    mdiv = mdiv + 1;
  end""", 800,
 """    $display("%0d cycles checked, %0d errors", n, errors);
    if (errors) $display("FAIL: the filter result is wrong");
    else $display("PASS: the filter result is correct in both modes");""")
LABS.append(dict(
  id="lp-g9", title="Slow the clock when idle", diff="Medium",
  problem="In idle mode the filter only needs one cycle in eight, but its flops still receive every clock edge and just hold their values. Give the filter a slower clock while idle. Rather than a second clock (with a clock mux, a new clock domain and its timing constraints), gate the clock with a periodic enable: one edge in eight.",
  tasks=["Run the power estimate: the filter's clock power is the same in idle as when active.",
         "Clock the filter registers through an icg whose enable is the same condition (!idle || tick).",
         "Run until the testbench passes and the power target is met."],
  learn="Lowering clock frequency in idle modes, and clock gating with a periodic enable as a safe way to divide a clock. " + POWER_NOTE,
  files={"design.v": G9_BAD, "icg.v": ICG, "tb.v": G9_TB}, order=["design.v", "icg.v", "tb.v"], readonly=["icg.v", "tb.v"],
  solution={"design.v": G9_OK},
  actions=["power"], power=dict(target=40), wave=["clk", "idle", "dut.u_hub.tick", "dut.u_hub.fclk", "acc"],
  quiz=[dict(q="Why does a slower clock save dynamic power but not energy per operation at the same voltage?", options=["It saves both", "Power is energy per operation times operations per second; fewer operations per second lowers power, each costs the same", "It saves neither", "It raises leakage"], answer=1, explain="To cut energy per operation you also need to lower the voltage, which a slower clock allows (DVFS)."),
        dict(q="What is the risk of switching between two real clocks with a plain mux?", options=["None", "A glitch or a too-short pulse on the output at the switch moment, which can corrupt flops", "More leakage", "Gray code errors"], answer=1, explain="Clock switching needs a glitch-free clock mux (synchronized enables on both clocks). Gating one clock avoids the problem altogether.")],
))
