from rvlib import *
import cores as C
from g_isa import once
import tbgen as T
from g_sc import sc_design

G = ("rv-ver", "RISC-V verification")

VERP = """
        li   x1, 0x200
        li   x2, 9
        li   x3, 4
        sub  x4, x2, x3         # 5
        sw   x4, 0(x1)
        auipc x5, 1
        lw   x6, 0(x1)
        bltu x3, x2, l1         # taken
        addi x7, x0, 99
l1:     add  x8, x6, x2         # 14
        sw   x8, 4(x1)
        jal  x9, l2
        addi x10, x0, 1
l2:     sw   x9, 8(x1)
        addi x11, x0, 5
l3:     addi x11, x11, -1
        bne  x11, x0, l3
        slt  x12, x4, x2
        sw   x12, 12(x1)
end:    j    end
"""


def packets(trace):
    return [(pc, rd if (we and rd) else 0, int(bool(we and rd)), wd if (we and rd) else 0, ins) for pc, ins, rd, wd, we in trace]


def sb_streams():
    words = assemble(VERP)
    x, mem, steps, tr = run(words)
    gold = packets(tr)
    regs = [0] * 32
    # bug A: the first sub behaves as add
    a = list(gold); b = list(gold); c = list(gold)
    regs = [0] * 32; done = False
    for i, (pc, rd, we, wd, ins) in enumerate(gold):
        if not done and (ins & 0x7F) == 0x33 and (ins >> 25) == 0x20:
            rs1 = (ins >> 15) & 31; rs2 = (ins >> 20) & 31
            a[i] = (pc, rd, we, (regs[rs1] + regs[rs2]) & M32, ins); done = True
        if we: regs[rd] = wd
    # bug B: the first taken bltu goes to pc+4 (acts like not taken): the NEXT packet has the wrong pc
    for i, (pc, rd, we, wd, ins) in enumerate(gold):
        if (ins & 0x7F) == 0x63 and ((ins >> 12) & 7) == 6 and i + 1 < len(gold):
            p = gold[i + 1]; b[i + 1] = (pc + 4, p[1], p[2], p[3], p[4]); break
    # bug C: the first auipc does not write its register (valid bit lost) but data and rd are still shown
    for i, (pc, rd, we, wd, ins) in enumerate(gold):
        if (ins & 0x7F) == 0x17:
            c[i] = (pc, rd, 0, wd, ins); break
    return gold, a, b, c


def sb_tb():
    gold, a, b, c = sb_streams()
    n = len(gold)
    def arr(name, s):
        return '\n'.join("    %s[%d] = {%s, 5'd%d, 1'b%d, %s};" % (name, i, hexw(p[0]), p[1], p[2], hexw(p[3])) for i, p in enumerate(s))
    def first(s):
        for i in range(n):
            if s[i][:4] != gold[i][:4]:
                # the scoreboard ignores wdata when no register is written
                return i
        return 999
    # truth: compared with the same rule as the solution scoreboard
    def same(p, q): return p[0] == q[0] and p[1] == q[1] and p[2] == q[2] and (not q[2] or p[3] == q[3])
    truth = [next((i for i in range(n) if not same(s[i], gold[i])), 999) for s in (a, b, c)]
    return f"""module tb;
  reg clk = 0, rst = 1, valid = 0;
  reg [69:0] G [0:{n - 1}]; reg [69:0] A [0:{n - 1}]; reg [69:0] B [0:{n - 1}]; reg [69:0] C [0:{n - 1}];
  reg [69:0] G_r, G_d, A_d, B_d, C_d;
  integer i, errors = 0;
  wire errg, erra, errb, errc; wire [31:0] ig, ia, ib, ic;
  // packet = {{pc[31:0], rd[4:0], we, wdata[31:0]}}
  rv_scoreboard sg (clk, rst, valid, G_d, G_r, errg, ig);
  rv_scoreboard sa (clk, rst, valid, A_d, G_r, erra, ia);
  rv_scoreboard sb (clk, rst, valid, B_d, G_r, errb, ib);
  rv_scoreboard sc (clk, rst, valid, C_d, G_r, errc, ic);
  always #5 clk = ~clk;
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
{arr('G', gold)}
{arr('A', a)}
{arr('B', b)}
{arr('C', c)}
    repeat (2) @(posedge clk); #1 rst = 0;
    for (i = 0; i < {n}; i = i + 1) begin
      G_r = G[i]; G_d = G[i]; A_d = A[i]; B_d = B[i]; C_d = C[i]; valid = 1; @(posedge clk); #1;
    end
    valid = 0; #2;
    // the faulty DUTs must be caught at exactly the instruction where they first differ
    if (errg) begin errors = errors + 1; $display("the CORRECT design was flagged (false alarm at instruction %0d)", ig); end else $display("correct design: no error flagged ok");
    if (erra && ia === {truth[0]}) $display("DUT A (sub does add): flagged at instruction %0d ok", ia);
    else begin errors = errors + 1; $display("DUT A (sub does add): %0s <-- expected the first error at instruction {truth[0]}", erra ? "flagged at the wrong instruction" : "NOT detected"); end
    if (errb && ib === {truth[1]}) $display("DUT B (bltu goes the wrong way): flagged at instruction %0d ok", ib);
    else begin errors = errors + 1; $display("DUT B (bltu goes the wrong way): %0s <-- expected the first error at instruction {truth[1]}", errb ? "flagged at the wrong instruction" : "NOT detected"); end
    if (errc && ic === {truth[2]}) $display("DUT C (auipc forgets to write): flagged at instruction %0d ok", ic);
    else begin errors = errors + 1; $display("DUT C (auipc forgets to write): %0s <-- expected the first error at instruction {truth[2]}", errc ? "flagged at the wrong instruction" : "NOT detected"); end
    if (errors == 0) $display("PASS: the scoreboard accepts the good design and catches all three bugs at the right instruction");
    else $display("FAIL: %0d problems", errors);
    $finish;
  end
endmodule
"""


SB_SOL = """// Scoreboard: compares the retire packet of the design under test with the reference model's packet (golden).
// packet = {pc[31:0], rd[4:0], we, wdata[31:0]}.  The first mismatch is remembered (err stays 1, first = its index).
module rv_scoreboard (input clk, rst, valid, input [69:0] dut, golden, output reg err, output reg [31:0] first);
  wire [31:0] dpc = dut[69:38], rpc = golden[69:38], dw = dut[31:0], rw = golden[31:0];
  wire [4:0]  drd = dut[37:33], rrd = golden[37:33];
  wire        dwe = dut[32],    rwe = golden[32];
  reg  [31:0] idx;
  // a result only matters when a register is really written
  wire mismatch = (dpc !== rpc) || (drd !== rrd) || (dwe !== rwe) || (rwe && (dw !== rw));
  always @(posedge clk) begin
    if (rst) begin err <= 1'b0; first <= 32'd0; idx <= 32'd0; end
    else if (valid) begin
      idx <= idx + 32'd1;
      if (mismatch && !err) begin err <= 1'b1; first <= idx; end
    end
  end
endmodule
"""
SB_BAD = once(SB_SOL, "wire mismatch = (dpc !== rpc) || (drd !== rrd) || (dwe !== rwe) || (rwe && (dw !== rw));", "wire mismatch = (dw !== rw);   // TODO: the data alone is not enough. Compare the whole packet.")


# ------------------------------------------------------------------ coverage
COV_SOL = """// Instruction-mix coverage: counts every instruction class and read-after-write pairs (an instruction that
// reads the register written by the instruction right before it). Used to see whether a test program exercises the design.
module rv_cov (input clk, rst, valid, input [31:0] instr,
               output reg [31:0] c_r, c_i, c_load, c_store, c_branch, c_jal, c_jalr, c_lui, c_auipc, c_raw);
  reg [4:0] prev_rd; reg prev_wr;
  wire [6:0] op = instr[6:0];
  wire [4:0] rs1 = instr[19:15], rs2 = instr[24:20], rd = instr[11:7];
  wire uses1 = (op == 7'b0110011) || (op == 7'b0010011) || (op == 7'b0000011) || (op == 7'b0100011) || (op == 7'b1100011) || (op == 7'b1100111);
  wire uses2 = (op == 7'b0110011) || (op == 7'b0100011) || (op == 7'b1100011);
  wire writes = !((op == 7'b0100011) || (op == 7'b1100011));
  wire raw = prev_wr && prev_rd != 5'd0 && ((uses1 && rs1 == prev_rd) || (uses2 && rs2 == prev_rd));
  always @(posedge clk) begin
    if (rst) begin
      c_r <= 0; c_i <= 0; c_load <= 0; c_store <= 0; c_branch <= 0; c_jal <= 0; c_jalr <= 0; c_lui <= 0; c_auipc <= 0; c_raw <= 0;
      prev_rd <= 0; prev_wr <= 0;
    end else if (valid) begin
      case (op)
        7'b0110011: c_r <= c_r + 1;
        7'b0010011: c_i <= c_i + 1;
        7'b0000011: c_load <= c_load + 1;
        7'b0100011: c_store <= c_store + 1;
        7'b1100011: c_branch <= c_branch + 1;
        7'b1101111: c_jal <= c_jal + 1;
        7'b1100111: c_jalr <= c_jalr + 1;
        7'b0110111: c_lui <= c_lui + 1;
        7'b0010111: c_auipc <= c_auipc + 1;
        default: ;
      endcase
      if (raw) c_raw <= c_raw + 1;
      prev_rd <= rd; prev_wr <= writes;
    end
  end
endmodule
"""
COV_BAD = COV_SOL
COV_BAD = once(COV_BAD, "        7'b0000011: c_load <= c_load + 1;\n", "        7'b0000011: c_i <= c_i + 1;\n")
COV_BAD = once(COV_BAD, "        7'b1100111: c_jalr <= c_jalr + 1;\n", "        7'b1100111: c_jal <= c_jal + 1;\n")
COV_BAD = once(COV_BAD, "wire raw = prev_wr && prev_rd != 5'd0 && (", "wire raw = prev_wr && (")
COV_BAD = COV_BAD.replace("// Instruction-mix coverage", "// TODO: the counters are wrong. Loads and jalr are counted under the wrong class and x0 dependencies are counted.\n// Instruction-mix coverage", 1)


def cov_tb():
    words = []
    for prog in (T.BASIC, T.FULL, T.HAZ, VERP, "jalr x0, x1, 0\nlui x3, 5\nsb x1, 0(x2)\nlw x0, 0(x1)\nadd x5, x0, x0\nadd x6, x5, x5"):
        words += assemble(prog)
    cls = {0x33: 0, 0x13: 1, 0x03: 2, 0x23: 3, 0x63: 4, 0x6F: 5, 0x67: 6, 0x37: 7, 0x17: 8}
    cnt = [0] * 9; raw = 0; prev = (0, False)
    for w in words:
        op = w & 0x7F; rs1 = (w >> 15) & 31; rs2 = (w >> 20) & 31; rd = (w >> 7) & 31
        cnt[cls[op]] += 1
        u1 = op in (0x33, 0x13, 0x03, 0x23, 0x63, 0x67); u2 = op in (0x33, 0x23, 0x63)
        if prev[1] and prev[0] != 0 and ((u1 and rs1 == prev[0]) or (u2 and rs2 == prev[0])): raw += 1
        prev = (rd, op not in (0x23, 0x63))
    n = len(words)
    v = '\n'.join("    W[%d] = %s;" % (i, hexw(w)) for i, w in enumerate(words))
    names = ['c_r', 'c_i', 'c_load', 'c_store', 'c_branch', 'c_jal', 'c_jalr', 'c_lui', 'c_auipc']
    chk = '\n'.join("    chk(%s, %d, \"%s\");" % (nm, cnt[i], nm.ljust(10)) for i, nm in enumerate(names)) + "\n    chk(c_raw, %d, \"c_raw     \");" % raw
    return f"""module tb;
  reg clk = 0, rst = 1, valid = 0; reg [31:0] instr = 0; reg [31:0] W [0:{n - 1}];
  wire [31:0] c_r, c_i, c_load, c_store, c_branch, c_jal, c_jalr, c_lui, c_auipc, c_raw;
  integer i, errors = 0;
  rv_cov dut (clk, rst, valid, instr, c_r, c_i, c_load, c_store, c_branch, c_jal, c_jalr, c_lui, c_auipc, c_raw);
  always #5 clk = ~clk;
  task chk(input [31:0] got, input integer e, input [8*10-1:0] nm); begin
    if (got === e) $display("%0s = %0d ok", nm, got);
    else begin errors = errors + 1; $display("%0s = %0d  <-- expected %0d", nm, got, e); end
  end endtask
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
{v}
    repeat (2) @(posedge clk); #1 rst = 0;
    for (i = 0; i < {n}; i = i + 1) begin instr = W[i]; valid = 1; @(posedge clk); #1; end
    valid = 0; #2;
{chk}
    if (errors == 0) $display("PASS: the coverage counters match the reference count for {n} instructions");
    else $display("FAIL: %0d counters are wrong", errors);
    $finish;
  end
endmodule
"""


# ------------------------------------------------------------------ constrained random generator
GEN_SOL = """// Constrained-random instruction generator. Every instruction it produces is legal for our RV32I subset:
//   R-type (funct7 0, or 0x20 for sub / sra only), I-type ALU (shifts with a clean immediate), lw / sw with base x0
//   and an aligned offset below 0x100, and lui.  A xorshift32 generator supplies the random bits.
module rv_gen (input clk, rst, next, output reg [31:0] instr);
  reg [31:0] s;
  wire [31:0] s1 = s ^ (s << 13), s2 = s1 ^ (s1 >> 17), s3 = s2 ^ (s2 << 5);
  always @(posedge clk) if (rst) s <= 32'h1234ABCD; else if (next) s <= s3;
  wire [4:0] rd = s[11:7], rs1 = s[19:15], rs2 = s[24:20];
  wire [2:0] f3 = s[14:12];
  wire [11:0] off = {4'b0, s[27:22], 2'b00};
  always @* begin
    case (s[6:4])
      3'd0, 3'd1: begin  // R-type
        instr = {((f3 == 3'd0 || f3 == 3'd5) ? {1'b0, s[28], 5'b0} : 7'b0), rs2, rs1, f3, rd, 7'b0110011};
      end
      3'd2, 3'd3: begin  // I-type ALU
        instr = {(f3 == 3'd1) ? {7'b0, s[24:20]} : (f3 == 3'd5) ? {1'b0, s[28], 5'b0, s[24:20]} : s[31:20], rs1, f3, rd, 7'b0010011};
      end
      3'd4: instr = {off, 5'b0, 3'b010, rd, 7'b0000011};                              // lw
      3'd5: instr = {off[11:5], rs2, 5'b0, 3'b010, off[4:0], 7'b0100011};             // sw
      3'd6: instr = {s[31:12], rd, 7'b0110111};                                       // lui
      default: instr = {(f3 == 3'd1) ? {7'b0, s[24:20]} : (f3 == 3'd5) ? {1'b0, s[28], 5'b0, s[24:20]} : s[31:20], rs1, f3, rd, 7'b0010011};
    endcase
  end
endmodule
"""
GEN_BAD = GEN_SOL
GEN_BAD = once(GEN_BAD, "        instr = {((f3 == 3'd0 || f3 == 3'd5) ? {1'b0, s[28], 5'b0} : 7'b0), rs2, rs1, f3, rd, 7'b0110011};", "        instr = {s[31:25], rs2, rs1, f3, rd, 7'b0110011};   // TODO: funct7 must be legal")
GEN_BAD = once(GEN_BAD, "        instr = {(f3 == 3'd1) ? {7'b0, s[24:20]} : (f3 == 3'd5) ? {1'b0, s[28], 5'b0, s[24:20]} : s[31:20], rs1, f3, rd, 7'b0010011};\n      end", "        instr = {s[31:20], rs1, f3, rd, 7'b0010011};   // TODO: shift immediates must be legal\n      end")
GEN_BAD = once(GEN_BAD, "      default: instr = {(f3 == 3'd1) ? {7'b0, s[24:20]} : (f3 == 3'd5) ? {1'b0, s[28], 5'b0, s[24:20]} : s[31:20], rs1, f3, rd, 7'b0010011};", "      default: instr = {s[31:20], rs1, f3, rd, 7'b0010011};")

GEN_TB = """module tb;
  reg clk = 0, rst = 1, next = 0; wire [31:0] instr;
  integer i, errors = 0, n_r = 0, n_i = 0, n_lw = 0, n_sw = 0, n_lui = 0, n_other = 0, distinct = 0, bad_shown = 0;
  reg [31:0] seen [0:2047]; integer j; reg dup;
  rv_gen dut (clk, rst, next, instr);
  always #5 clk = ~clk;
  function legal(input [31:0] w); reg [6:0] op, f7; reg [2:0] f3; begin
    op = w[6:0]; f7 = w[31:25]; f3 = w[14:12]; legal = 0;
    case (op)
      7'b0110011: legal = (f7 == 7'h00) || (f7 == 7'h20 && (f3 == 3'd0 || f3 == 3'd5));
      7'b0010011: legal = (f3 == 3'd1) ? (f7 == 7'h00) : (f3 == 3'd5) ? (f7 == 7'h00 || f7 == 7'h20) : 1'b1;
      7'b0000011: legal = (f3 == 3'd2) && w[19:15] == 5'd0 && w[21:20] == 2'b00 && w[31:28] == 4'd0;
      7'b0100011: legal = (f3 == 3'd2) && w[19:15] == 5'd0 && w[8:7] == 2'b00 && w[31:28] == 4'd0;
      7'b0110111: legal = 1'b1;
      default: legal = 1'b0;
    endcase
  end endfunction
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    repeat (2) @(posedge clk); #1 rst = 0;
    for (i = 0; i < 2000; i = i + 1) begin
      next = 1; @(posedge clk); #1; next = 0; #1;
      if (!legal(instr)) begin
        errors = errors + 1;
        if (bad_shown < 6) begin bad_shown = bad_shown + 1; $display("illegal instruction 0x%08h (opcode %b, funct3 %b, funct7 %b)", instr, instr[6:0], instr[14:12], instr[31:25]); end
      end
      case (instr[6:0])
        7'b0110011: n_r = n_r + 1;  7'b0010011: n_i = n_i + 1;  7'b0000011: n_lw = n_lw + 1;
        7'b0100011: n_sw = n_sw + 1; 7'b0110111: n_lui = n_lui + 1; default: n_other = n_other + 1;
      endcase
      dup = 0; for (j = 0; j < distinct; j = j + 1) if (seen[j] === instr) dup = 1;
      if (!dup && distinct < 2048) begin seen[distinct] = instr; distinct = distinct + 1; end
    end
    $display("2000 instructions: R=%0d I=%0d lw=%0d sw=%0d lui=%0d other=%0d, %0d different words", n_r, n_i, n_lw, n_sw, n_lui, n_other, distinct);
    if (errors != 0) begin $display("FAIL: %0d of 2000 instructions are illegal", errors); end
    else if (n_r < 100 || n_i < 100 || n_lw < 100 || n_sw < 100 || n_lui < 100) $display("FAIL: some instruction class is generated less than 100 times in 2000");
    else if (distinct < 1500) $display("FAIL: only %0d different instructions, the generator is not random enough", distinct);
    else $display("PASS: 2000 legal instructions, every class well covered, %0d different words", distinct);
    $finish;
  end
endmodule
"""

# ------------------------------------------------------------------ capstone
CAP_IMM = once(C.IMM, "3'd4: imm = {{11{i[31]}}, i[31], i[19:12], i[20], i[30:21], 1'b0};         // J-type", "3'd4: imm = {{11{i[31]}}, i[31], i[30:21], i[20], i[19:12], 1'b0};         // J-type")
CAP_BR = once(C.BRCMP, "3'b110: taken = (a <  b);                    // bltu", "3'b110: taken = ($signed(a) <  $signed(b));  // bltu")
CAP_MD = once(C.MAINDEC, "7'b0010111: begin regwrite = 1; alusrc = 1; asrc = 2'd1; immsrc = 3'd3; end", "7'b0010111: begin regwrite = 1; alusrc = 1; asrc = 2'd0; immsrc = 3'd3; end")
CAP_START = '\n'.join(["// CAPSTONE: three independent bugs are hidden in this single-cycle core (one in the immediate generator,",
                       "// one in the branch comparator and one in the main decoder). Use only the testbench output to find them.", CAP_IMM, C.ALU, C.RF, CAP_BR, CAP_MD, C.ALUDEC, C.SC_TOP])

LABS = [
dict(id="rv-ver-sb", title="Verification: write a scoreboard",
 problem="Verification asks one question: does the design do what the reference model says? A scoreboard compares the design's retire packets (pc, destination register, write enable, data) with the reference model's. This one looks only at the data, so it misses two of three bugs.",
 tasks=["Read how the testbench feeds one good design and three faulty ones (A: sub acts like add, B: bltu goes the wrong way, C: auipc forgets to write).", "Compare the whole packet in rv_scoreboard, ignoring wdata when no register is written.", "Run: every bug must be flagged at exactly the first instruction where the packets differ, and the good design must never be flagged."],
 learn="A checker that looks at too little lets bugs through; a checker that compares too much gives false alarms (data of an instruction that writes nothing is not defined). The first mismatch matters most: everything after it is a consequence.",
 design=SB_BAD, sol=SB_SOL, tb=sb_tb(),
 quiz=[dict(q="Why does the scoreboard report only the FIRST mismatch?", options=["Later mismatches are usually consequences of the first one", "To save memory", "Because the reference model stops", "To hide bugs"], answer=0, explain="After the first divergence the two executions no longer agree, so later errors only add noise."),
       dict(q="Which fields of a retire packet matter for an instruction that writes no register?", options=["Only pc, rd/we", "wdata as well", "Nothing", "The whole word"], answer=0, explain="With we = 0 the data field is undefined and must not be compared.")]),

dict(id="rv-ver-cov", title="Verification: functional coverage",
 problem="Tests pass, but how do you know they exercised the design? A coverage collector counts what the test program did: how many instructions of each class and how many read-after-write pairs. This one puts loads and jalr under the wrong class and counts x0 dependencies.",
 tasks=["Fix the counter of lw (it is a load, not an I-type) and of jalr (not jal).", "A RAW pair means an instruction reads the register written by the one right before; x0 never counts.", "Run: 122 instructions from five programs are counted and compared with the reference count."],
 learn="Coverage turns \"the tests passed\" into \"the tests exercised these cases\". The interesting holes are in crosses: dependent instructions, load followed by use, taken branches.",
 design=COV_BAD, sol=COV_SOL, tb=cov_tb(),
 quiz=[dict(q="A test suite passes but never executes a jalr. What does coverage tell you?", options=["Nothing about jalr was verified", "Everything is fine", "jalr is correct", "The design is slower"], answer=0, explain="A passing test only proves the cases it ran; the empty bin for jalr shows a hole."),
       dict(q="Why does a RAW pair never count x0?", options=["x0 is constant zero so there is no real dependency", "x0 is the return register", "It saves a counter", "x0 cannot be read"], answer=0, explain="Writing x0 has no effect, so the next instruction cannot depend on it.")]),

dict(id="rv-ver-rand", title="Verification: constrained-random stimulus",
 problem="Directed tests only cover what you thought of. A constrained-random generator produces many legal instructions that exercise unexpected combinations. The generator below produces R-type and I-type instructions with random funct7 and immediates, so it emits illegal instructions (a sub with funct3 = 1, shifts with garbage in the immediate).",
 tasks=["Make funct7 of the R-type legal: 0x00, or 0x20 only for sub (funct3 = 0) and sra (funct3 = 5).", "Make the immediate of slli / srli / srai legal (upper bits 0, or 0x20 for srai).", "Run: 2000 instructions are checked for legality, class balance and variety."],
 learn="Random without constraints is mostly illegal; constraints keep the stimulus inside the legal space, randomness finds the combinations you did not think of. The legality checker in the testbench plays the role of the constraint solver.",
 design=GEN_BAD, sol=GEN_SOL, tb=GEN_TB,
 quiz=[dict(q="What is the purpose of constraints in random stimulus?", options=["Keep the random instructions legal and useful", "Make the simulation faster", "Remove randomness", "Replace the checker"], answer=0, explain="Constraints define the legal space; random picks points inside it."),
       dict(q="Why does the generator use a seed like 32'h1234ABCD?", options=["A fixed seed makes a failing test reproducible", "To save power", "It is required by RISC-V", "To avoid x0"], answer=0, explain="Reproducible randomness lets you rerun the exact failing stimulus when debugging.")]),

dict(id="rv-cap", title="Capstone: debug the processor",
 problem="No hints this time. A single-cycle core runs a program that tests lui, auipc, signed and unsigned branches, jal and jalr, and some of the results are wrong. Three independent bugs are hidden in three different modules. Use the testbench output and the waveform like a real verification engineer.",
 tasks=["Run and read which result words are wrong.", "Work backwards: which instruction produces each wrong word, and which module handles it?", "Fix all three bugs. Do not rewrite modules: the bugs are one line each."],
 learn="Debug is a loop: observe, hypothesise, check in the waveform, fix, rerun. The reference model told you what should have happened; the waveform shows where the design disagreed.",
 design=CAP_START, sol=sc_design(), tb=T.core_tb('sc', T.FULL, T.FULL_LABELS, 300, 'rv_sc'),
 quiz=[dict(q="A program gives the right answer for add, sub and loads but a wrong auipc result. Where do you look first?", options=["Main decoder: the source of the ALU A input", "The register file", "The data memory", "The clock"], answer=0, explain="auipc adds the immediate to PC, so the decoder's asrc selection is the first suspect."),
       dict(q="After a fix, what should you do?", options=["Rerun the whole test, not only the failing case", "Stop", "Delete the testbench", "Add more bugs"], answer=0, explain="A fix can break something else; rerun everything.")]),
]
