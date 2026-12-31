import random
from g_isa import once

G = ("rv-hdl", "HDL building blocks")

HDR = "module tb;\n  reg clk = 0; always #5 clk = ~clk; integer i, errors = 0;\n"
def fin(msg):
    return f"""    if (errors == 0) $display("PASS: {msg}");
    else $display("FAIL: %0d mismatches", errors);
    $finish;
  end
endmodule
"""

# ---------------------------------------------------------------- 1 flopenr
FLOPENR = """// 8-bit register with synchronous reset and enable. Reset wins over enable.
module rv_flopenr (input clk, reset, en, input [7:0] d, output reg [7:0] q);
  always @(posedge clk)
    if (reset)   q <= 8'd0;
    else if (en) q <= d;
endmodule
"""
FLOPENR_BAD = once(FLOPENR, "    if (reset)   q <= 8'd0;\n    else if (en) q <= d;", "    if (en) begin\n      if (reset) q <= 8'd0;\n      else       q <= d;\n    end")
FLOPENR_BAD = FLOPENR_BAD.replace("// 8-bit register", "// TODO: reset must work even when en = 0.\n// 8-bit register", 1)
FLOPENR_TB = HDR + """  reg reset = 1, en = 0; reg [7:0] d = 0; wire [7:0] q; reg [7:0] e = 0;
  rv_flopenr dut (clk, reset, en, d, q);
  always @(posedge clk) if (reset) e <= 0; else if (en) e <= d;
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    @(negedge clk);
    for (i = 0; i < 300; i = i + 1) begin
      reset = (i < 2) || ($urandom % 8 == 0); en = $urandom % 2; d = $urandom;
      @(negedge clk);
      if (q !== e) begin errors = errors + 1; if (errors < 6) $display("cycle %0d: q = %0d, expected %0d (reset=%b en=%b)", i, q, e, reset, en); end
    end
""" + fin("reset and enable behave as the register in the book (300 cycles)")

# ---------------------------------------------------------------- 2 async reset
FLOPA = """// Flip-flop with ASYNCHRONOUS reset: q clears as soon as reset rises, no clock needed.
module rv_flopr_async (input clk, reset, input [3:0] d, output reg [3:0] q);
  always @(posedge clk, posedge reset)
    if (reset) q <= 4'd0;
    else       q <= d;
endmodule
"""
FLOPA_BAD = once(FLOPA, "always @(posedge clk, posedge reset)", "always @(posedge clk)").replace("// Flip-flop with", "// TODO: this reset is synchronous. Make it asynchronous.\n// Flip-flop with", 1)
FLOPA_TB = HDR + """  reg reset = 0; reg [3:0] d = 0; wire [3:0] q;
  rv_flopr_async dut (clk, reset, d, q);
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    @(negedge clk); d = 4'hA; @(negedge clk);
    if (q !== 4'hA) begin errors = errors + 1; $display("normal capture failed: q = %h", q); end else $display("captures d on the clock edge ok");
    // raise reset in the middle of a cycle: q must clear at once
    #2 reset = 1; #1;
    if (q !== 4'h0) begin errors = errors + 1; $display("reset between clock edges did not clear q (q = %h)  <-- asynchronous reset needed", q); end else $display("clears immediately, before any clock edge ok");
    @(negedge clk); d = 4'h5; @(negedge clk);
    if (q !== 4'h0) begin errors = errors + 1; $display("q must stay 0 while reset is high"); end else $display("stays 0 while reset is high ok");
    reset = 0; @(negedge clk);
    if (q !== 4'h5) begin errors = errors + 1; $display("did not resume after reset (q = %h)", q); end else $display("resumes after reset ok");
""" + fin("the reset is asynchronous")

# ---------------------------------------------------------------- 3 synchroniser
SYNC = """// Two-flop synchroniser: brings an asynchronous input into the clk domain. q is d delayed by two clock cycles.
module rv_sync (input clk, d, output reg q);
  reg n1;
  always @(posedge clk) begin
    n1 <= d;
    q  <= n1;
  end
endmodule
"""
SYNC_BAD = once(SYNC, "    q  <= n1;", "    q  <= d;").replace("// Two-flop", "// TODO: the output must come from the second flop, not straight from d.\n// Two-flop", 1)
SYNC_TB = HDR + """  reg d = 0; wire q; reg d1 = 0, d2 = 0;
  rv_sync dut (clk, d, q);
  always @(posedge clk) begin d1 <= d; d2 <= d1; end
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    repeat (3) @(negedge clk);
    for (i = 0; i < 200; i = i + 1) begin
      d = $urandom % 2; @(negedge clk);
      if (q !== d2) begin errors = errors + 1; if (errors < 6) $display("cycle %0d: q = %b, expected %b (d delayed by two cycles)", i, q, d2); end
    end
""" + fin("q is d delayed by exactly two cycles")

# ---------------------------------------------------------------- 4 priority
PRIO = """// Priority circuit: y is one-hot and marks the HIGHEST bit set in a (a[3] has the highest priority). a = 0 gives y = 0.
module rv_priority (input [3:0] a, output reg [3:0] y);
  always @* begin
    casez (a)
      4'b1???: y = 4'b1000;
      4'b01??: y = 4'b0100;
      4'b001?: y = 4'b0010;
      4'b0001: y = 4'b0001;
      default: y = 4'b0000;
    endcase
  end
endmodule
"""
PRIO_BAD = once(PRIO, "      4'b1???: y = 4'b1000;\n      4'b01??: y = 4'b0100;\n      4'b001?: y = 4'b0010;\n      4'b0001: y = 4'b0001;\n",
                "      4'b???1: y = 4'b0001;\n      4'b??10: y = 4'b0010;\n      4'b?100: y = 4'b0100;\n      4'b1000: y = 4'b1000;\n").replace("// Priority circuit", "// TODO: the priority is the wrong way round.\n// Priority circuit", 1)
def prio_tb():
    rows = []
    for a in range(16):
        e = 0 if a == 0 else 1 << (a.bit_length() - 1)
        rows.append("    a = 4'd%d; #2; if (y !== 4'd%d) begin errors = errors + 1; $display(\"a = %%b -> y = %%b, expected %s\", a, y); end" % (a, e, format(e, '04b')))
    return HDR.replace("reg clk = 0; always #5 clk = ~clk; ", "") + "  reg [3:0] a; wire [3:0] y; rv_priority dut (a, y);\n  initial begin\n    $dumpfile(\"dump.vcd\"); $dumpvars(0, tb);\n" + '\n'.join(rows) + '\n' + fin("all 16 inputs give the right one-hot output")

# ---------------------------------------------------------------- 5 seven segment
SEG = {0: '1111110', 1: '0110000', 2: '1101101', 3: '1111001', 4: '0110011', 5: '1011011', 6: '1011111', 7: '1110000', 8: '1111111', 9: '1111011',
       10: '1110111', 11: '0011111', 12: '1001110', 13: '0111101', 14: '1001111', 15: '1000111'}
SEVEN = "// Seven-segment decoder for a hex digit. segs = {a, b, c, d, e, f, g}, 1 = lit.\nmodule rv_sevenseg (input [3:0] data, output reg [6:0] segs);\n  always @* begin\n    case (data)\n" + \
    ''.join("      4'd%d: segs = 7'b%s;\n" % (k, v) for k, v in SEG.items()) + "      default: segs = 7'b0000000;\n    endcase\n  end\nendmodule\n"
SEVEN_BAD = once(SEVEN, "      4'd4: segs = 7'b0110011;\n", "      4'd4: segs = 7'b0110001;\n")
SEVEN_BAD = once(SEVEN_BAD, "      4'd9: segs = 7'b1111011;\n", "      4'd9: segs = 7'b1111111;\n")
SEVEN_BAD = once(SEVEN_BAD, "      4'd14: segs = 7'b1001111;\n", "").replace("// Seven-segment", "// TODO: three digits are wrong or missing (4, 9 and E). Check each segment against the picture.\n// Seven-segment", 1)
def seven_tb():
    rows = '\n'.join("    data = 4'd%d; #2; if (segs !== 7'b%s) begin errors = errors + 1; $display(\"digit %%h: segs = %%b, expected %s\", data, segs); end" % (k, v, v) for k, v in SEG.items())
    return "module tb;\n  integer errors = 0; reg [3:0] data; wire [6:0] segs; rv_sevenseg dut (data, segs);\n  initial begin\n    $dumpfile(\"dump.vcd\"); $dumpvars(0, tb);\n" + rows + '\n' + fin("all 16 hex digits light the right segments")
SEG_HTML = """<pre style="line-height:1.1">   aaa
  f   b      segs = {a,b,c,d,e,f,g}
  f   b      0 = abcdef lit, g off
   ggg       1 = b and c lit
  e   c
  e   c
   ddd</pre>"""

# ---------------------------------------------------------------- 6 divide by 3 FSM
DIV3 = """// Divide-by-3 FSM (Moore): y is high for one clock cycle out of every three, starting right after reset.
module rv_div3 (input clk, reset, output y);
  localparam S0 = 2'd0, S1 = 2'd1, S2 = 2'd2;
  reg [1:0] state, nextstate;
  always @(posedge clk) if (reset) state <= S0; else state <= nextstate;
  always @* case (state)
    S0: nextstate = S1;
    S1: nextstate = S2;
    S2: nextstate = S0;
    default: nextstate = S0;
  endcase
  assign y = (state == S0);
endmodule
"""
DIV3_BAD = once(DIV3, "    S2: nextstate = S0;", "    S2: nextstate = S1;").replace("// Divide-by-3", "// TODO: the loop never returns to S0, so y fires only once. Fix the state diagram.\n// Divide-by-3", 1)
DIV3_TB = HDR + """  reg reset = 1; wire y;
  rv_div3 dut (clk, reset, y);
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    repeat (2) @(negedge clk); reset = 0;
    for (i = 0; i < 30; i = i + 1) begin
      #1;
      if (y !== ((i % 3) == 0)) begin errors = errors + 1; if (errors < 6) $display("cycle %0d: y = %b, expected %b", i, y, (i % 3) == 0); end
      @(negedge clk);
    end
""" + fin("y is high exactly one cycle in three for 30 cycles")

# ---------------------------------------------------------------- 7 moore pattern
MOORE = """// Moore pattern detector: y = 1 in the cycle after the input was 0 and then 1 ("01").
module rv_moore (input clk, reset, a, output y);
  localparam S0 = 2'd0, S1 = 2'd1, S2 = 2'd2;      // S0 idle or last bit 1, S1 last bit 0, S2 saw 0 then 1
  reg [1:0] state, nextstate;
  always @(posedge clk) if (reset) state <= S0; else state <= nextstate;
  always @* case (state)
    S0: nextstate = a ? S0 : S1;
    S1: nextstate = a ? S2 : S1;
    S2: nextstate = a ? S0 : S1;
    default: nextstate = S0;
  endcase
  assign y = (state == S2);
endmodule
"""
MOORE_BAD = once(MOORE, "    S2: nextstate = a ? S0 : S1;", "    S2: nextstate = a ? S2 : S1;").replace("// Moore pattern", "// TODO: after S2, a 1 must go back to S0 (the pattern 0 1 needs a new 0 first).\n// Moore pattern", 1)
MOORE_TB = HDR + """  reg reset = 1, a = 0; wire y; reg p1 = 1, p2 = 1;
  rv_moore dut (clk, reset, a, y);
  always @(posedge clk) if (reset) begin p1 <= 1; p2 <= 1; end else begin p2 <= p1; p1 <= a; end
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    repeat (2) @(negedge clk); reset = 0;
    for (i = 0; i < 300; i = i + 1) begin
      a = $urandom % 2; @(negedge clk);
      if (y !== (p2 == 0 && p1 == 1)) begin errors = errors + 1; if (errors < 6) $display("cycle %0d: y = %b, expected %b (last inputs %b%b)", i, y, (p2 == 0 && p1 == 1), p2, p1); end
    end
""" + fin("y flags every 0-then-1 in 300 random inputs")

# ---------------------------------------------------------------- 8 mealy pattern
MEALY = """// Mealy pattern detector: y = 1 in the SAME cycle in which a 1 arrives right after a 0. It reacts to the input at once.
module rv_mealy (input clk, reset, a, output y);
  localparam S0 = 1'b0, S1 = 1'b1;                  // S0 idle or last bit 1, S1 last bit 0
  reg state, nextstate;
  always @(posedge clk) if (reset) state <= S0; else state <= nextstate;
  always @* case (state)
    S0: nextstate = a ? S0 : S1;
    S1: nextstate = a ? S0 : S1;
  endcase
  assign y = (state == S1) & a;
endmodule
"""
MEALY_BAD = once(MEALY, "  assign y = (state == S1) & a;", "  assign y = (state == S1);").replace("// Mealy pattern", "// TODO: a Mealy output depends on the input as well as the state.\n// Mealy pattern", 1)
MEALY_TB = HDR + """  reg reset = 1, a = 0; wire y; reg last = 1;
  rv_mealy dut (clk, reset, a, y);
  always @(posedge clk) if (reset) last <= 1; else last <= a;
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    repeat (2) @(negedge clk); reset = 0;
    for (i = 0; i < 300; i = i + 1) begin
      a = $urandom % 2; #1;                                   // the input just changed: y must follow within the cycle
      if (y !== (last == 0 && a == 1)) begin errors = errors + 1; if (errors < 6) $display("cycle %0d: a = %b y = %b, expected %b", i, a, y, (last == 0 && a == 1)); end
      @(negedge clk);
    end
""" + fin("y reacts in the same cycle as the input")

# ---------------------------------------------------------------- 9 counter
CNT = """// 4-bit counter. Priority: reset, then load, then count (only if en).
module rv_counter (input clk, reset, load, en, input [3:0] d, output reg [3:0] q);
  always @(posedge clk)
    if (reset)     q <= 4'd0;
    else if (load) q <= d;
    else if (en)   q <= q + 4'd1;
endmodule
"""
CNT_BAD = once(CNT, "    else if (load) q <= d;\n    else if (en)   q <= q + 4'd1;", "    else if (en)   q <= q + 4'd1;\n    else if (load) q <= d;").replace("// 4-bit counter.", "// TODO: load must have priority over counting.\n// 4-bit counter.", 1)
CNT_TB = HDR + """  reg reset = 1, load = 0, en = 0; reg [3:0] d = 0; wire [3:0] q; reg [3:0] e = 0;
  rv_counter dut (clk, reset, load, en, d, q);
  always @(posedge clk) if (reset) e <= 0; else if (load) e <= d; else if (en) e <= e + 1;
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    @(negedge clk);
    for (i = 0; i < 400; i = i + 1) begin
      reset = (i < 2) || ($urandom % 20 == 0); load = $urandom % 5 == 0; en = $urandom % 4 != 0; d = $urandom;
      @(negedge clk);
      if (q !== e) begin errors = errors + 1; if (errors < 6) $display("cycle %0d: q = %0d, expected %0d (load=%b en=%b)", i, q, e, load, en); end
    end
""" + fin("reset, load, enable and wrap-around all behave (400 cycles)")

# ---------------------------------------------------------------- 10 shift register
SHR = """// 8-bit shift register with parallel load. Shifts LEFT: sin enters at bit 0 and bit 7 leaves as sout.
module rv_shiftreg (input clk, reset, load, sin, input [7:0] d, output reg [7:0] q, output sout);
  always @(posedge clk)
    if (reset)     q <= 8'd0;
    else if (load) q <= d;
    else           q <= {q[6:0], sin};
  assign sout = q[7];
endmodule
"""
SHR_BAD = once(SHR, "    else           q <= {q[6:0], sin};", "    else           q <= {sin, q[7:1]};").replace("// 8-bit shift register", "// TODO: the shift goes the wrong way for the sout = q[7] output.\n// 8-bit shift register", 1)
SHR_TB = HDR + """  reg reset = 1, load = 0, sin = 0; reg [7:0] d = 0; wire [7:0] q; wire sout; reg [7:0] e = 0;
  rv_shiftreg dut (clk, reset, load, sin, d, q, sout);
  always @(posedge clk) if (reset) e <= 0; else if (load) e <= d; else e <= {e[6:0], sin};
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    @(negedge clk);
    for (i = 0; i < 300; i = i + 1) begin
      reset = (i < 2) || ($urandom % 30 == 0); load = $urandom % 8 == 0; sin = $urandom % 2; d = $urandom;
      @(negedge clk);
      if (q !== e || sout !== e[7]) begin errors = errors + 1; if (errors < 6) $display("cycle %0d: q = %b sout = %b, expected %b %b", i, q, sout, e, e[7]); end
    end
""" + fin("parallel load, left shift and sout are right (300 cycles)")

# ---------------------------------------------------------------- 11 RAM
RAM = """// 64 x 32 RAM: synchronous write (only when we = 1), asynchronous (combinational) read.
module rv_ram (input clk, we, input [5:0] addr, input [31:0] wd, output [31:0] rd);
  reg [31:0] mem [0:63];
  always @(posedge clk) if (we) mem[addr] <= wd;
  assign rd = mem[addr];
endmodule
"""
RAM_BAD = once(RAM, "always @(posedge clk) if (we) mem[addr] <= wd;", "always @(posedge clk) mem[addr] <= wd;").replace("// 64 x 32 RAM", "// TODO: a write must happen only when we = 1.\n// 64 x 32 RAM", 1)
RAM_TB = HDR + """  reg we = 0; reg [5:0] addr = 0; reg [31:0] wd = 0; wire [31:0] rd; reg [31:0] m [0:63]; reg [63:0] known = 0;
  rv_ram dut (clk, we, addr, wd, rd);
  always @(posedge clk) if (we) begin m[addr] <= wd; known[addr] <= 1; end
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    @(negedge clk);
    for (i = 0; i < 600; i = i + 1) begin
      we = $urandom % 3 == 0; addr = $urandom % 16; wd = $urandom; #1;
      if (known[addr] && rd !== m[addr]) begin errors = errors + 1; if (errors < 6) $display("cycle %0d: read mem[%0d] = %h, expected %h", i, addr, rd, m[addr]); end
      @(negedge clk);
    end
""" + fin("writes only when we = 1 and the read is combinational")

# ---------------------------------------------------------------- 12 multiplier
MUL = """// Signed and unsigned 8 x 8 multipliers. ps treats a and b as two's complement, pu as unsigned.
module rv_mul (input [7:0] a, b, output [15:0] ps, pu);
  assign ps = $signed(a) * $signed(b);
  assign pu = a * b;
endmodule
"""
MUL_BAD = once(MUL, "assign ps = $signed(a) * $signed(b);", "assign ps = a * b;").replace("// Signed and unsigned", "// TODO: ps must multiply two's complement numbers.\n// Signed and unsigned", 1)
MUL_TB = "module tb;\n  integer i, errors = 0; reg [7:0] a, b; wire [15:0] ps, pu; reg signed [15:0] es; reg [15:0] eu;\n  rv_mul dut (a, b, ps, pu);\n  initial begin\n    $dumpfile(\"dump.vcd\"); $dumpvars(0, tb);\n" + """    for (i = 0; i < 3000; i = i + 1) begin
      if (i < 9) begin a = (i % 3 == 0) ? 8'h80 : (i % 3 == 1) ? 8'hFF : 8'h7F; b = (i / 3 == 0) ? 8'h80 : (i / 3 == 1) ? 8'hFF : 8'h02; end
      else begin a = $urandom; b = $urandom; end
      es = $signed(a) * $signed(b); eu = a * b; #1;
      if (ps !== es || pu !== eu) begin errors = errors + 1; if (errors < 6) $display("a = %0d b = %0d: signed product %0d (expected %0d), unsigned %0d (expected %0d)", $signed(a), $signed(b), $signed(ps), es, pu, eu); end
    end
""" + fin("signed and unsigned products are right for 3000 operand pairs")


def L(id, title, problem, tasks, learn, bad, sol, tb, q, html=None):
    d = dict(id=id, title=title, problem=problem, tasks=tasks, learn=learn, design=bad, sol=sol, tb=tb, quiz=q)
    if html: d['html'] = html
    return d

LABS = [
 L("rv-hdl-flopenr", "Register with enable and reset", "The register file, PC and pipeline registers are all this block: a flip-flop with a synchronous reset and an enable. Here the reset is ignored whenever en = 0.", ["Look at the nesting of if statements.", "Reset must win over everything, enable only matters after that.", "Run: 300 random cycles are compared with a reference."], "Priority in an always block is the order of if / else if. Synchronous reset means reset is just another input of the D logic.", FLOPENR_BAD, FLOPENR, FLOPENR_TB,
   [dict(q="In `if (reset) ... else if (en) ...`, which has priority?", options=["reset", "en", "They are equal", "The clock"], answer=0, explain="The first condition that is true wins, so reset overrides enable."), dict(q="What does synchronous reset mean?", options=["The reset takes effect at the next clock edge", "The reset acts immediately", "The reset needs two clocks", "The reset is optional"], answer=0, explain="Reset is sampled by the clock like any other input.")]),
 L("rv-hdl-async", "Asynchronous reset", "Some blocks must reset without a clock, for example at power-up. This flop was written with a synchronous reset: raising reset between clock edges does nothing until the next edge.", ["Add the reset to the sensitivity list: `posedge reset`.", "Run: reset is raised in the middle of a clock cycle and q must clear at once."], "Async reset is in the sensitivity list; sync reset is not. Async reset assertion is immediate, but its release must still be synchronised to the clock in real designs.", FLOPA_BAD, FLOPA, FLOPA_TB,
   [dict(q="Which sensitivity list gives an asynchronous active-high reset?", options=["posedge clk, posedge reset", "posedge clk", "negedge clk", "*"], answer=0, explain="The always block wakes on a reset edge as well as the clock edge."), dict(q="What is the risk when an asynchronous reset is released near a clock edge?", options=["Recovery/removal violation, so the flop can go metastable", "None", "The clock stops", "q becomes 1"], answer=0, explain="That is why reset release is synchronised.")]),
 L("rv-hdl-sync", "Two-flop synchroniser", "A signal from another clock domain can change right at the clock edge and make a flop metastable. The standard fix is two flops in a row. This one drives q from the first-stage input instead of the second flop.", ["Find where q is assigned.", "q must take the value of the first flop n1.", "Run: q must equal d delayed by exactly two cycles."], "The first flop may go metastable; it has a whole cycle to settle before the second flop samples it. Two flops give a very long mean time between failures.", SYNC_BAD, SYNC, SYNC_TB,
   [dict(q="Why two flops in series?", options=["The first may go metastable and gets a cycle to settle", "To double the speed", "To invert the signal", "To save area"], answer=0, explain="The second flop samples a signal that has had a full clock period to resolve."), dict(q="How much latency does a 2-flop synchroniser add?", options=["Two clock cycles", "Zero", "One half cycle", "Ten cycles"], answer=0, explain="q is d delayed by two destination clock cycles.")]),
 L("rv-hdl-priority", "Priority circuit with casez", "A priority circuit marks the most important request. Here the cases are ordered so that the LOWEST set bit wins.", ["Remember: casez takes the first matching case.", "Order the cases so that a[3] is checked first.", "Run: all 16 inputs are checked."], "casez with ? as don't-care is how priority is written in RTL. A default branch gives every output a value and avoids latches.", PRIO_BAD, PRIO, prio_tb(),
   [dict(q="In casez, what does ? mean?", options=["Don't care (matches 0 or 1)", "Unknown", "High impedance only", "Error"], answer=0, explain="z and ? match any bit in the case item."), dict(q="Why is there a default branch?", options=["So y is assigned for every input and no latch is inferred", "To speed up simulation", "It is optional style only", "To reset the circuit"], answer=0, explain="Missing assignments in a combinational always block create latches.")]),
 L("rv-hdl-sevenseg", "Seven-segment decoder", "A hex digit goes to a seven-segment display. Three digits are wrong or missing. Compare each pattern with the picture.", ["Which segments does a 4 light? A 9? An E?", "Fix the case items.", "Run: all 16 digits are checked."], "A decoder is a table in a case statement. The default branch should be explicit.", SEVEN_BAD, SEVEN, seven_tb(),
   [dict(q="How many segments does the digit 1 light?", options=["Two", "One", "Three", "Four"], answer=0, explain="Segments b and c."), dict(q="What kind of logic is a case-based decoder?", options=["Combinational", "Sequential", "Clock-gated", "Analog"], answer=0, explain="The output depends only on the current input.")], SEG_HTML),
 L("rv-hdl-div3", "FSM: divide by 3", "A Moore FSM with three states makes y high one cycle out of three. The state diagram has a wrong arrow.", ["Draw the three states in a ring: S0 to S1 to S2 to S0.", "Fix the next-state logic.", "Run: y is checked for 30 cycles."], "A finite state machine is a state register, next-state logic and output logic. In a Moore machine the output depends on the state only.", DIV3_BAD, DIV3, DIV3_TB,
   [dict(q="In a Moore FSM the output depends on", options=["The state only", "The state and the input", "The input only", "The clock only"], answer=0, explain="That also makes the output change only at clock edges."), dict(q="How many flip-flops are needed to encode three states?", options=["Two", "One", "Three", "Four"], answer=0, explain="Two bits encode up to four states.")]),
 L("rv-hdl-moore", "FSM: pattern detector (Moore)", "Detect an input 0 followed by a 1. The Moore output is high in the cycle AFTER the 1 was seen. One transition is wrong: after the pattern, another 1 must not keep y high.", ["Follow the arrows from S2.", "Fix S2 on input 1.", "Run: 300 random inputs are compared with a shift-register model."], "A Moore detector needs a state for 'pattern just seen', so it needs one more state than the Mealy detector.", MOORE_BAD, MOORE, MOORE_TB,
   [dict(q="Why does the Moore detector need an extra state?", options=["The output must come from a state alone", "To save power", "For the reset", "It does not"], answer=0, explain="In a Moore machine the 'pattern seen' fact must be remembered as a state."), dict(q="When does the Moore output rise relative to the final input bit?", options=["One cycle later", "In the same cycle", "Two cycles earlier", "Never"], answer=0, explain="It changes after the clock edge that captures the input.")]),
 L("rv-hdl-mealy", "FSM: pattern detector (Mealy)", "The same pattern detector as a Mealy machine reacts in the same cycle in which the 1 arrives. This one forgot that a Mealy output depends on the input too.", ["Look at the assign y.", "y must be high only when the state says 'last was 0' AND the input is 1.", "Run: y is checked right after each input change."], "Mealy machines use fewer states and answer one cycle earlier, but their outputs can glitch and form timing paths from input to output.", MEALY_BAD, MEALY, MEALY_TB,
   [dict(q="Which machine usually needs fewer states?", options=["Mealy", "Moore", "Both the same", "Neither"], answer=0, explain="Mealy outputs can use the input, so fewer states are needed."), dict(q="A Mealy output is a function of", options=["State and input", "State only", "Input only", "Clock only"], answer=0, explain="That is the definition.")]),
 L("rv-hdl-counter", "Counter with load and enable", "A 4-bit counter with reset, parallel load and enable. The if / else order lets counting beat loading.", ["The order of the else-if chain is the priority.", "Load must be checked before counting.", "Run: 400 random cycles including wrap-around."], "The PC of a processor is exactly this: reset, load (a jump) or count (PC + 4).", CNT_BAD, CNT, CNT_TB,
   [dict(q="What happens to a 4-bit counter at 15 + 1?", options=["It wraps to 0", "It saturates at 15", "It becomes X", "It stops"], answer=0, explain="Four bits cannot hold 16, so the carry is lost and the value wraps."), dict(q="Which if branch has the highest priority in an if / else-if chain?", options=["The first one", "The last one", "The longest one", "All equal"], answer=0, explain="Conditions are tested in order.")]),
 L("rv-hdl-shiftreg", "Shift register with parallel load", "A shift register with parallel load, used for serial links and UARTs. Bits are shifted the wrong way for the output taken from bit 7.", ["For a left shift, drop q[7] and bring sin in at bit 0.", "Fix the shift line.", "Run: load, shift and sout are compared."], "Serial in, serial out: the bit that leaves is q[7] and the new bit enters at q[0].", SHR_BAD, SHR, SHR_TB,
   [dict(q="A left shift by 1 in binary does what to the value?", options=["Doubles it", "Halves it", "Negates it", "Nothing"], answer=0, explain="Shifting left multiplies by 2 (as long as nothing falls out)."), dict(q="What is `{q[6:0], sin}`?", options=["A concatenation: the 7 low bits then sin", "A subtraction", "A power", "An array index"], answer=0, explain="Braces concatenate vectors, MSB first.")]),
 L("rv-hdl-ram", "RAM: write enable and read", "A 64-word RAM with a synchronous write and an asynchronous read, the model of a data memory. The write enable is missing, so it writes on every clock edge.", ["Find the always block that writes the memory.", "Write only when we is high.", "Run: random reads and writes are compared with a model."], "Without a write enable every clock overwrites the cell at the current address, which destroys data when an address only changes to read.", RAM_BAD, RAM, RAM_TB,
   [dict(q="An asynchronous read means", options=["The output follows the address without waiting for a clock", "The output changes only at the clock edge", "The memory cannot be read", "The memory is slow"], answer=0, explain="rd = mem[addr] is combinational."), dict(q="How many address bits for 64 words?", options=["6", "4", "8", "64"], answer=0, explain="2^6 = 64.")]),
 L("rv-hdl-mul", "Signed and unsigned multiplier", "Multiplying in Verilog is easy, but signed numbers are not: the operands must be declared or cast as signed. The signed product here treats the bits as unsigned.", ["Where is the signed product built?", "Use $signed(a) * $signed(b).", "Run: corner cases and 3000 random pairs."], "The same bits mean different numbers as signed and unsigned. 0xFF is -1 or 255, and the product differs.", MUL_BAD, MUL, MUL_TB,
   [dict(q="What is 8'hFF * 8'hFF as signed 8-bit operands?", options=["1", "65025", "-1", "0"], answer=0, explain="(-1) x (-1) = 1; unsigned it would be 255 x 255 = 65025."), dict(q="In RISC-V which instructions do signed and unsigned multiply high parts?", options=["mulh, mulhu, mulhsu (M extension)", "add and sub", "slt and sltu", "lw and sw"], answer=0, explain="The M extension has separate high-part variants for signed and unsigned operands.")]),
]


# ======================= write-it-yourself RTL labs (empty bodies) =======================
def W(id, title, problem, tasks, learn, sol, bad, tb, q):
    return L(id, title, problem, tasks, learn, bad, sol, tb, q)

MUX4 = "// 4:1 multiplexer, 8 bits wide: y = d0 when s = 0, d1 when s = 1, d2 when s = 2, d3 when s = 3.\nmodule rv_mux4 (input [7:0] d0, d1, d2, d3, input [1:0] s, output [7:0] y);\n  assign y = s[1] ? (s[0] ? d3 : d2) : (s[0] ? d1 : d0);\nendmodule\n"
MUX4_W = "// WRITE THIS: 4:1 multiplexer, 8 bits wide: y = d0 when s = 0, d1 when s = 1, d2 when s = 2, d3 when s = 3.\nmodule rv_mux4 (input [7:0] d0, d1, d2, d3, input [1:0] s, output [7:0] y);\n  // your RTL here\n  assign y = 8'd0;\nendmodule\n"
MUX4_TB = "module tb;\n  integer i, errors = 0; reg [7:0] d0, d1, d2, d3; reg [1:0] s; wire [7:0] y; reg [7:0] e;\n  rv_mux4 dut (d0, d1, d2, d3, s, y);\n  initial begin\n    $dumpfile(\"dump.vcd\"); $dumpvars(0, tb);\n    for (i = 0; i < 200; i = i + 1) begin\n      d0 = $urandom; d1 = $urandom; d2 = $urandom; d3 = $urandom; s = i % 4;\n      e = (s == 0) ? d0 : (s == 1) ? d1 : (s == 2) ? d2 : d3; #1;\n      if (y !== e) begin errors = errors + 1; if (errors < 6) $display(\"s = %0d: y = %h, expected %h\", s, y, e); end\n    end\n" + fin("all four inputs are selected correctly")

ADD = "// 8-bit adder built from full adders. {cout, sum} = a + b + cin. Use the module rv_fa below for each bit.\nmodule rv_fa (input a, b, cin, output s, cout);\n  assign s = a ^ b ^ cin;\n  assign cout = (a & b) | (a & cin) | (b & cin);\nendmodule\nmodule rv_add8 (input [7:0] a, b, input cin, output [7:0] sum, output cout);\n  wire [8:0] c;\n  assign c[0] = cin;\n  genvar i;\n  generate for (i = 0; i < 8; i = i + 1) begin : gb\n    rv_fa fa (a[i], b[i], c[i], sum[i], c[i+1]);\n  end endgenerate\n  assign cout = c[8];\nendmodule\n"
ADD_W = ADD.split("module rv_add8")[0].replace("// 8-bit adder built from", "// WRITE rv_add8: 8-bit adder built from") + "module rv_add8 (input [7:0] a, b, input cin, output [7:0] sum, output cout);\n  // chain eight rv_fa instances with a generate loop (carry c[i] into bit i)\n  assign sum = 8'd0;\n  assign cout = 1'b0;\nendmodule\n"
ADD_TB = "module tb;\n  integer i, errors = 0; reg [7:0] a, b; reg cin; wire [7:0] sum; wire cout; reg [8:0] e;\n  rv_add8 dut (a, b, cin, sum, cout);\n  initial begin\n    $dumpfile(\"dump.vcd\"); $dumpvars(0, tb);\n    for (i = 0; i < 1000; i = i + 1) begin\n      a = (i < 3) ? 8'hFF : $urandom; b = (i < 3) ? i : $urandom; cin = $urandom; e = a + b + cin; #1;\n      if ({cout, sum} !== e) begin errors = errors + 1; if (errors < 6) $display(\"%0d + %0d + %b = %0d, got %0d\", a, b, cin, e, {cout, sum}); end\n    end\n" + fin("1000 additions including carry out")

DEC = "// 3-to-8 decoder with enable: y is one-hot for a, all zeros when en = 0.\nmodule rv_dec38 (input en, input [2:0] a, output reg [7:0] y);\n  always @* begin\n    y = 8'd0;\n    if (en) y[a] = 1'b1;\n  end\nendmodule\n"
DEC_W = "// WRITE THIS: 3-to-8 decoder with enable: y is one-hot for a, all zeros when en = 0.\nmodule rv_dec38 (input en, input [2:0] a, output reg [7:0] y);\n  // your RTL here\n  always @* y = 8'd0;\nendmodule\n"
DEC_TB = "module tb;\n  integer i, errors = 0; reg en; reg [2:0] a; wire [7:0] y; reg [7:0] e;\n  rv_dec38 dut (en, a, y);\n  initial begin\n    $dumpfile(\"dump.vcd\"); $dumpvars(0, tb);\n    for (i = 0; i < 16; i = i + 1) begin\n      en = i[3]; a = i[2:0]; e = en ? (8'd1 << a) : 8'd0; #1;\n      if (y !== e) begin errors = errors + 1; $display(\"en=%b a=%0d: y = %b, expected %b\", en, a, y, e); end\n    end\n" + fin("all 16 combinations of en and a")

CMP = "// Magnitude comparator for 8-bit numbers: eq, lt, gt. slt/sgt treat the inputs as signed.\nmodule rv_cmp (input [7:0] a, b, output eq, lt, gt, slt, sgt);\n  assign eq = (a == b);\n  assign lt = (a < b);\n  assign gt = (a > b);\n  assign slt = ($signed(a) < $signed(b));\n  assign sgt = ($signed(a) > $signed(b));\nendmodule\n"
CMP_W = "// WRITE THIS: magnitude comparator for 8-bit numbers: eq, lt, gt (unsigned) and slt, sgt (signed).\nmodule rv_cmp (input [7:0] a, b, output eq, lt, gt, slt, sgt);\n  // your RTL here\n  assign eq = 1'b0; assign lt = 1'b0; assign gt = 1'b0; assign slt = 1'b0; assign sgt = 1'b0;\nendmodule\n"
CMP_TB = "module tb;\n  integer i, errors = 0; reg [7:0] a, b; wire eq, lt, gt, slt, sgt;\n  rv_cmp dut (a, b, eq, lt, gt, slt, sgt);\n  initial begin\n    $dumpfile(\"dump.vcd\"); $dumpvars(0, tb);\n    for (i = 0; i < 2000; i = i + 1) begin\n      a = $urandom; b = (i % 5 == 0) ? a : $urandom; if (i == 1) begin a = 8'h80; b = 8'h7F; end #1;\n      if (eq !== (a == b) || lt !== (a < b) || gt !== (a > b) || slt !== ($signed(a) < $signed(b)) || sgt !== ($signed(a) > $signed(b))) begin errors = errors + 1; if (errors < 6) $display(\"a=%0d b=%0d: eq%b lt%b gt%b slt%b sgt%b\", a, b, eq, lt, gt, slt, sgt); end\n    end\n" + fin("signed and unsigned comparisons agree")

RF = "// Register file: 8 x 16 bits, two combinational read ports, one synchronous write port. Register 0 always reads 0.\nmodule rv_rf8 (input clk, we, input [2:0] ra1, ra2, wa, input [15:0] wd, output [15:0] rd1, rd2);\n  reg [15:0] r [0:7];\n  always @(posedge clk) if (we && wa != 3'd0) r[wa] <= wd;\n  assign rd1 = (ra1 == 3'd0) ? 16'd0 : r[ra1];\n  assign rd2 = (ra2 == 3'd0) ? 16'd0 : r[ra2];\nendmodule\n"
RF_W = "// WRITE THIS: register file: 8 x 16 bits, two combinational read ports, one synchronous write port. Register 0 always reads 0 and ignores writes.\nmodule rv_rf8 (input clk, we, input [2:0] ra1, ra2, wa, input [15:0] wd, output [15:0] rd1, rd2);\n  // your RTL here\n  assign rd1 = 16'd0; assign rd2 = 16'd0;\nendmodule\n"
RF_TB = HDR + "  reg we = 0; reg [2:0] ra1 = 0, ra2 = 0, wa = 0; reg [15:0] wd = 0; wire [15:0] rd1, rd2; reg [15:0] m [0:7];\n  rv_rf8 dut (clk, we, ra1, ra2, wa, wd, rd1, rd2);\n  initial for (i = 0; i < 8; i = i + 1) m[i] = 0;\n  reg [7:0] w = 0;\n  always @(posedge clk) if (we && wa != 0) begin m[wa] <= wd; w[wa] <= 1; end\n  initial begin\n    $dumpfile(\"dump.vcd\"); $dumpvars(0, tb);\n    @(negedge clk);\n    for (i = 0; i < 500; i = i + 1) begin\n      we = $urandom % 2; wa = $urandom; wd = $urandom; ra1 = $urandom; ra2 = $urandom; #1;\n      if ((ra1 == 0 && rd1 !== 0) || (ra1 != 0 && w[ra1] && rd1 !== m[ra1]) || (ra2 == 0 && rd2 !== 0) || (ra2 != 0 && w[ra2] && rd2 !== m[ra2])) begin errors = errors + 1; if (errors < 6) $display(\"cycle %0d: rd1[%0d] = %h rd2[%0d] = %h\", i, ra1, rd1, ra2, rd2); end\n      @(negedge clk);\n    end\n" + fin("two read ports, one write port, register 0 is zero")

ROM = "// 16 x 8 ROM holding the first 16 values of the sequence 3, 10, 17, ... (3 + 7 * addr), asynchronous read.\nmodule rv_rom (input [3:0] addr, output [7:0] data);\n  reg [7:0] mem [0:15];\n  integer k;\n  initial for (k = 0; k < 16; k = k + 1) mem[k] = 3 + 7 * k;\n  assign data = mem[addr];\nendmodule\n"
ROM_W = "// WRITE THIS: 16 x 8 ROM holding 3 + 7 * addr at each address (3, 10, 17, ...), asynchronous read. Fill it in an initial block.\nmodule rv_rom (input [3:0] addr, output [7:0] data);\n  // your RTL here\n  assign data = 8'd0;\nendmodule\n"
ROM_TB = "module tb;\n  integer i, errors = 0; reg [3:0] addr; wire [7:0] data;\n  rv_rom dut (addr, data);\n  initial begin\n    $dumpfile(\"dump.vcd\"); $dumpvars(0, tb);\n    for (i = 0; i < 16; i = i + 1) begin\n      addr = i; #1;\n      if (data !== 3 + 7 * i) begin errors = errors + 1; $display(\"rom[%0d] = %0d, expected %0d\", i, data, 3 + 7 * i); end\n    end\n" + fin("all 16 words are right")

LABS += [
 W("rv-hdl-w-mux4", "Write it: 4:1 multiplexer", "Write the RTL from the specification in the comment. The starter compiles but outputs zero.", ["Choose assign with ?: or an always @* with case.", "Run: each select value is checked with random data."], "A mux is the basic way a datapath chooses between sources, for example the ALU result or a loaded value.", MUX4, MUX4_W, MUX4_TB,
   [dict(q="How many select bits does a 4:1 mux need?", options=["2", "1", "4", "8"], answer=0, explain="log2(4) = 2."), dict(q="Which RTL style makes a combinational mux?", options=["assign with ?: or always @* with a full case", "always @(posedge clk)", "initial block", "a latch"], answer=0, explain="Combinational logic must assign the output for every input combination.")]),
 W("rv-hdl-w-adder", "Write it: ripple-carry adder", "A full adder module is given. Build an 8-bit adder out of eight of them with a generate loop.", ["Declare a carry vector c[8:0] with c[0] = cin.", "Instantiate rv_fa in a generate for loop.", "Run: 1000 additions including carry out."], "A ripple-carry adder chains the carry from bit to bit. It is simple but its delay grows with the width, which is why fast adders use lookahead.", ADD, ADD_W, ADD_TB,
   [dict(q="What limits the speed of a ripple-carry adder?", options=["The carry rippling through every bit", "The sum XOR", "The clock", "The inputs"], answer=0, explain="The last sum bit waits for the carry from all lower bits."), dict(q="What does a generate loop do?", options=["Creates repeated hardware at elaboration time", "Runs a loop at run time", "Generates test data", "Makes a clock"], answer=0, explain="It replicates module instances or logic when the design is elaborated.")]),
 W("rv-hdl-w-decoder", "Write it: 3-to-8 decoder with enable", "Write a decoder that raises exactly one output for the address, or none when disabled. It is the heart of every register-file write and bus address decoder.", ["Start from all zeros so no latch is inferred.", "Set the selected bit only when en is high.", "Run: all 16 combinations are checked."], "A decoder turns a binary number into a one-hot select. The enable makes it usable as part of a larger address decoder.", DEC, DEC_W, DEC_TB,
   [dict(q="How many outputs does a 4-to-16 decoder have?", options=["16", "4", "8", "2"], answer=0, explain="2^4 outputs, one-hot."), dict(q="Why assign y = 0 first in an always @* block?", options=["So y has a value in every path and no latch is made", "To reset the flop", "It is required syntax", "For speed"], answer=0, explain="A default assignment removes the unassigned paths.")]),
 W("rv-hdl-w-cmp", "Write it: signed and unsigned comparator", "Write a comparator with both unsigned (eq, lt, gt) and signed (slt, sgt) results, exactly what a RISC-V branch unit needs for blt, bltu, bge and bgeu.", ["Use ==, < and >.", "For the signed outputs, cast both operands with $signed().", "Run: 2000 random pairs plus the 0x80 versus 0x7F corner."], "The same two bit patterns can compare differently as signed and unsigned: 0x80 is 128 unsigned but -128 signed.", CMP, CMP_W, CMP_TB,
   [dict(q="Which RISC-V instruction compares unsigned?", options=["bltu", "blt", "beq", "jal"], answer=0, explain="bltu and bgeu are the unsigned branches."), dict(q="Is 8'h80 less than 8'h7F unsigned?", options=["No", "Yes", "Equal", "Undefined"], answer=0, explain="128 is greater than 127 unsigned; signed it is -128, which is less.")]),
 W("rv-hdl-w-regfile", "Write it: register file with zero register", "Write a small register file: two read ports, one write port, and register 0 hard-wired to zero. This is the register file of a RISC-V core, only smaller.", ["Declare reg [15:0] r [0:7] and write on the clock when we is high and wa is not 0.", "Read combinationally; return 0 for address 0.", "Run: random reads and writes are compared with a model."], "x0 reads as zero and ignores writes. That is why mv, nop and many pseudo-instructions need no special hardware.", RF, RF_W, RF_TB,
   [dict(q="Why does x0 ignore writes?", options=["It is the constant zero register", "It is slower", "It is reserved for the PC", "It holds ra"], answer=0, explain="Hard-wiring zero gives free constants and a discard target."), dict(q="How many read ports does a RISC-V register file need?", options=["Two", "One", "Three", "Four"], answer=0, explain="Instructions read up to two source registers per cycle.")]),
 W("rv-hdl-w-rom", "Write it: ROM with an initial block", "Write a 16-word ROM that holds 3 + 7 x address. Instruction memories are ROMs filled the same way, from a file or a formula.", ["Declare a 16 x 8 array.", "Fill it in an initial block with a for loop.", "Read it with an assign."], "In simulation an initial block fills a memory. With $readmemh the same array can load a program from a hex file.", ROM, ROM_W, ROM_TB,
   [dict(q="Which system task loads a memory from a hex file?", options=["$readmemh", "$display", "$finish", "$random"], answer=0, explain="$readmemh reads hexadecimal values into an array."), dict(q="How many address bits does a 16-word ROM need?", options=["4", "16", "2", "8"], answer=0, explain="2^4 = 16.")]),
]
