import random
from rvlib import *
import cores as C

G = ("rv-isa", "RISC-V ISA: fields, immediates and ALU")


def once(s, old, new):
    assert s.count(old) == 1, (old, s.count(old))
    return s.replace(old, new)


FMT_TABLE = """<table class="mm"><tr><th>Format</th><th>31..25</th><th>24..20</th><th>19..15</th><th>14..12</th><th>11..7</th><th>6..0</th></tr>
<tr><td>R</td><td>funct7</td><td>rs2</td><td>rs1</td><td>funct3</td><td>rd</td><td>opcode</td></tr>
<tr><td>I</td><td colspan="2">imm[11:0]</td><td>rs1</td><td>funct3</td><td>rd</td><td>opcode</td></tr>
<tr><td>S</td><td>imm[11:5]</td><td>rs2</td><td>rs1</td><td>funct3</td><td>imm[4:0]</td><td>opcode</td></tr>
<tr><td>B</td><td>imm[12|10:5]</td><td>rs2</td><td>rs1</td><td>funct3</td><td>imm[4:1|11]</td><td>opcode</td></tr>
<tr><td>U</td><td colspan="4">imm[31:12]</td><td>rd</td><td>opcode</td></tr>
<tr><td>J</td><td colspan="4">imm[20|10:1|11|19:12]</td><td>rd</td><td>opcode</td></tr></table>"""

# ------------------------------------------------------------------ 1. fields
FIELDS_SOL = """// Split a 32-bit RISC-V instruction into its fields and name its format.
// fmt: 0 R, 1 I, 2 S, 3 B, 4 U, 5 J, 7 not in our subset
module rv_fields (input [31:0] instr, output [6:0] opcode, funct7, output [4:0] rd, rs1, rs2,
                  output [2:0] funct3, output reg [2:0] fmt);
  assign opcode = instr[6:0];
  assign rd     = instr[11:7];
  assign funct3 = instr[14:12];
  assign rs1    = instr[19:15];
  assign rs2    = instr[24:20];
  assign funct7 = instr[31:25];
  always @* begin
    case (opcode)
      7'b0110011: fmt = 3'd0;                                // add, sub, and, ...
      7'b0010011, 7'b0000011, 7'b1100111: fmt = 3'd1;        // addi..., lw, jalr
      7'b0100011: fmt = 3'd2;                                // sw
      7'b1100011: fmt = 3'd3;                                // beq...
      7'b0110111, 7'b0010111: fmt = 3'd4;                    // lui, auipc
      7'b1101111: fmt = 3'd5;                                // jal
      default: fmt = 3'd7;
    endcase
  end
endmodule
"""
FIELDS_BAD = FIELDS_SOL
FIELDS_BAD = once(FIELDS_BAD, "assign rs1    = instr[19:15];", "assign rs1    = instr[24:20];")
FIELDS_BAD = once(FIELDS_BAD, "assign rs2    = instr[24:20];", "assign rs2    = instr[19:15];")
FIELDS_BAD = once(FIELDS_BAD, "assign funct7 = instr[31:25];", "assign funct7 = {1'b0, instr[30:25]};")
FIELDS_BAD = once(FIELDS_BAD, "7'b0110111, 7'b0010111: fmt = 3'd4;                    // lui, auipc", "7'b0110111: fmt = 3'd4;                                // lui")
FIELDS_BAD = FIELDS_BAD.replace("// Split a 32-bit", "// TODO: this decoder has bugs. Compare every field with the format table in the lab brief.\n// Split a 32-bit")


def fields_tb():
    prog = """add x5, x6, x7
sub x3, x1, x2
addi x10, x11, -7
lw x8, 12(x9)
sw x14, 20(x15)
beq x1, x2, 8
lui x4, 0x12345
auipc x6, 3
jal x1, 16
jalr x0, x1, 0
srai x9, x10, 3
sra x12, x13, x14""".split('\n')
    rows = []
    for l in prog:
        w = assemble(l)[0]
        op = w & 0x7F
        fmt = {0x33: 0, 0x13: 1, 0x03: 1, 0x67: 1, 0x23: 2, 0x63: 3, 0x37: 4, 0x17: 4, 0x6F: 5}[op]
        rows.append((w, op, (w >> 25) & 0x7F, (w >> 7) & 31, (w >> 15) & 31, (w >> 20) & 31, (w >> 12) & 7, fmt, l))
    n = len(rows)
    v = '\n'.join("    T[%d] = {%s, %s, 7'd%d, 5'd%d, 5'd%d, 5'd%d, 3'd%d, 3'd%d}; N[%d] = \"%s\";" % (i, hexw(r[0]), "7'd%d" % r[1], r[2], r[3], r[4], r[5], r[6], r[7], i, r[8].ljust(18)) for i, r in enumerate(rows))
    return f"""module tb;
  reg [31:0] instr; wire [6:0] opcode, funct7; wire [4:0] rd, rs1, rs2; wire [2:0] funct3, fmt;
  reg [31+7+7+5+5+5+3+3:0] T [0:{n - 1}]; reg [8*18-1:0] N [0:{n - 1}];
  reg [31:0] ti; reg [6:0] eop, ef7; reg [4:0] erd, ers1, ers2; reg [2:0] ef3, efm;
  integer i, errors = 0;
  rv_fields dut (.instr(instr), .opcode(opcode), .funct7(funct7), .rd(rd), .rs1(rs1), .rs2(rs2), .funct3(funct3), .fmt(fmt));
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
{v}
    for (i = 0; i < {n}; i = i + 1) begin
      {{ti, eop, ef7, erd, ers1, ers2, ef3, efm}} = T[i];
      instr = ti; #5;
      if ({{opcode, funct7, rd, rs1, rs2, funct3, fmt}} === {{eop, ef7, erd, ers1, ers2, ef3, efm}})
        $display("%0s ok", N[i]);
      else begin
        errors = errors + 1;
        $display("%0s  <-- rs1/rs2/rd/funct3/funct7/fmt = %0d/%0d/%0d/%0d/%0d/%0d, expected %0d/%0d/%0d/%0d/%0d/%0d", N[i],
                 rs1, rs2, rd, funct3, funct7, fmt, ers1, ers2, erd, ef3, ef7, efm);
      end
    end
    if (errors == 0) $display("PASS: all {n} instructions decoded correctly");
    else $display("FAIL: %0d of {n} instructions decoded wrong", errors);
    $finish;
  end
endmodule
"""


# ------------------------------------------------------------------ 2. encoder
ENC_SOL = """// "Assemble by hand": build a 32-bit instruction word from its fields.
// fmt: 0 R, 1 I, 2 S, 3 B, 4 U, 5 J.  imm holds the full immediate (for B and J it is the byte offset, bit 0 = 0).
module rv_enc (input [2:0] fmt, input [6:0] opcode, funct7, input [4:0] rd, rs1, rs2, input [2:0] funct3,
               input [31:0] imm, output reg [31:0] instr);
  always @* begin
    case (fmt)
      3'd0: instr = {funct7, rs2, rs1, funct3, rd, opcode};                                    // R
      3'd1: instr = {imm[11:0], rs1, funct3, rd, opcode};                                      // I
      3'd2: instr = {imm[11:5], rs2, rs1, funct3, imm[4:0], opcode};                           // S
      3'd3: instr = {imm[12], imm[10:5], rs2, rs1, funct3, imm[4:1], imm[11], opcode};         // B
      3'd4: instr = {imm[31:12], rd, opcode};                                                  // U
      3'd5: instr = {imm[20], imm[10:1], imm[11], imm[19:12], rd, opcode};                     // J
      default: instr = 32'b0;
    endcase
  end
endmodule
"""
ENC_BAD = ENC_SOL
ENC_BAD = once(ENC_BAD, "3'd2: instr = {imm[11:5], rs2, rs1, funct3, imm[4:0], opcode};", "3'd2: instr = {imm[4:0], rs2, rs1, funct3, imm[11:5], opcode};")
ENC_BAD = once(ENC_BAD, "3'd3: instr = {imm[12], imm[10:5], rs2, rs1, funct3, imm[4:1], imm[11], opcode};", "3'd3: instr = {imm[11], imm[10:5], rs2, rs1, funct3, imm[4:1], imm[12], opcode};")
ENC_BAD = ENC_BAD.replace("// \"Assemble by hand\"", "// TODO: S-type and B-type words come out wrong. Check the immediate bit positions in the format table.\n// \"Assemble by hand\"")


def enc_tb():
    T = []
    def add(fmt, op, f7, rd, rs1, rs2, f3, imm, asm): T.append((fmt, op, f7, rd, rs1, rs2, f3, imm & M32, assemble(asm)[0], asm))
    add(0, 0x33, 0, 5, 6, 7, 0, 0, "add x5, x6, x7")
    add(0, 0x33, 0x20, 3, 1, 2, 0, 0, "sub x3, x1, x2")
    add(1, 0x13, 0, 10, 11, 0, 0, -7, "addi x10, x11, -7")
    add(1, 0x03, 0, 8, 9, 0, 2, 12, "lw x8, 12(x9)")
    add(2, 0x23, 0, 0, 15, 14, 2, 20, "sw x14, 20(x15)")
    add(2, 0x23, 0, 0, 3, 4, 2, -36, "sw x4, -36(x3)")
    add(3, 0x63, 0, 0, 1, 2, 0, 8, "beq x1, x2, 8")
    add(3, 0x63, 0, 0, 5, 6, 1, -16, "bne x5, x6, -16")
    add(3, 0x63, 0, 0, 7, 8, 4, 2048 + 4, "blt x7, x8, 2052")
    add(4, 0x37, 0, 4, 0, 0, 0, 0x12345000, "lui x4, 0x12345")
    add(5, 0x6F, 0, 1, 0, 0, 0, 2048, "jal x1, 2048")
    add(5, 0x6F, 0, 2, 0, 0, 0, -1000, "jal x2, -1000")
    n = len(T)
    v = '\n'.join("    A[%d] = {3'd%d, 7'd%d, 7'd%d, 5'd%d, 5'd%d, 5'd%d, 3'd%d, %s, %s}; N[%d] = \"%s\";" % (i, t[0], t[1], t[2], t[3], t[4], t[5], t[6], hexw(t[7]), hexw(t[8]), i, t[9].ljust(20)) for i, t in enumerate(T))
    return f"""module tb;
  reg [2:0] fmt; reg [6:0] opcode, funct7; reg [4:0] rd, rs1, rs2; reg [2:0] funct3; reg [31:0] imm; wire [31:0] instr, expw;
  reg [3+7+7+5+5+5+3+32+32-1:0] A [0:{n - 1}]; reg [8*20-1:0] N [0:{n - 1}];
  reg [31:0] e; integer i, errors = 0;
  rv_enc dut (.fmt(fmt), .opcode(opcode), .funct7(funct7), .rd(rd), .rs1(rs1), .rs2(rs2), .funct3(funct3), .imm(imm), .instr(instr));
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
{v}
    for (i = 0; i < {n}; i = i + 1) begin
      {{fmt, opcode, funct7, rd, rs1, rs2, funct3, imm, e}} = A[i]; #5;
      if (instr === e) $display("%0s -> 0x%08h ok", N[i], instr);
      else begin errors = errors + 1; $display("%0s -> 0x%08h  <-- expected 0x%08h (differs in bits %b)", N[i], instr, e, instr ^ e); end
    end
    if (errors == 0) $display("PASS: all {n} instructions encoded correctly");
    else $display("FAIL: %0d of {n} encodings are wrong", errors);
    $finish;
  end
endmodule
"""


# ------------------------------------------------------------------ 3. immediates
IMM_BAD = C.IMM
IMM_BAD = once(IMM_BAD, "3'd2: imm = {{19{i[31]}}, i[31], i[7], i[30:25], i[11:8], 1'b0};           // B-type", "3'd2: imm = {{19{i[31]}}, i[31], i[30:25], i[11:8], i[7], 1'b0};           // B-type")
IMM_BAD = once(IMM_BAD, "3'd4: imm = {{11{i[31]}}, i[31], i[19:12], i[20], i[30:21], 1'b0};         // J-type", "3'd4: imm = {{11{i[31]}}, i[31], i[30:21], i[20], i[19:12], 1'b0};         // J-type")
IMM_BAD = IMM_BAD.replace("// Immediate generator.", "// TODO: B-type and J-type immediates are scrambled. The format table shows where every bit comes from.\n// Immediate generator.")


def imm_tb():
    T = []
    for asm in ["addi x1, x2, -7", "addi x1, x2, 2047", "lw x3, 12(x4)", "sw x5, -20(x6)", "sw x5, 36(x6)", "beq x1, x2, 8", "bne x1, x2, -16",
                "blt x1, x2, 2052", "bge x1, x2, -4092", "lui x4, 0x12345", "auipc x4, 0xFFFFF", "jal x1, 2048", "jal x1, -1000", "jal x1, 1048574"]:
        w = assemble(asm)[0]; op = w & 0x7F
        k = {0x13: 0, 0x03: 0, 0x23: 1, 0x63: 2, 0x37: 3, 0x17: 3, 0x6F: 4}[op]
        T.append((w, k, immediates(w)[k], asm))
    n = len(T)
    v = '\n'.join("    A[%d] = {%s, 3'd%d, %s}; N[%d] = \"%s\";" % (i, hexw(t[0]), t[1], hexw(t[2]), i, t[3].ljust(22)) for i, t in enumerate(T))
    return f"""module tb;
  reg [31:0] i_in; reg [2:0] src; wire [31:0] imm;
  reg [66:0] A [0:{n - 1}]; reg [8*22-1:0] N [0:{n - 1}];
  reg [31:0] e; integer i, errors = 0;
  rv_imm dut (.i(i_in), .immsrc(src), .imm(imm));
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
{v}
    for (i = 0; i < {n}; i = i + 1) begin
      {{i_in, src, e}} = A[i]; #5;
      if (imm === e) $display("%0s imm = 0x%08h ok", N[i], imm);
      else begin errors = errors + 1; $display("%0s imm = 0x%08h  <-- expected 0x%08h", N[i], imm, e); end
    end
    if (errors == 0) $display("PASS: all {n} immediates are right");
    else $display("FAIL: %0d of {n} immediates are wrong", errors);
    $finish;
  end
endmodule
"""


# ------------------------------------------------------------------ 4. ALU
ALU_BAD = C.ALU
ALU_BAD = once(ALU_BAD, "4'd1: y = a - b;", "4'd1: y = b - a;")
ALU_BAD = once(ALU_BAD, "4'd6: y = {31'b0, a < b};", "4'd6: y = {31'b0, $signed(a) < $signed(b)};")
ALU_BAD = once(ALU_BAD, "4'd9: y = $signed(a) >>> b[4:0];", "4'd9: y = a >> b[4:0];")
ALU_BAD = ALU_BAD.replace("// ALU.", "// TODO: three operations are wrong (sub, sltu and sra). Fix them.\n// ALU.")


def alu_tb():
    rnd = random.Random(7)
    ops = {0: lambda a, b: a + b, 1: lambda a, b: a - b, 2: lambda a, b: a & b, 3: lambda a, b: a | b, 4: lambda a, b: a ^ b,
           5: lambda a, b: int(s32(a) < s32(b)), 6: lambda a, b: int(a < b), 7: lambda a, b: a << (b & 31), 8: lambda a, b: a >> (b & 31),
           9: lambda a, b: s32(a) >> (b & 31)}
    names = ['add', 'sub', 'and', 'or', 'xor', 'slt', 'sltu', 'sll', 'srl', 'sra']
    vec = [(5, 3), (3, 5), (0xFFFFFFFB, 3), (3, 0xFFFFFFFB), (0x80000000, 1), (0xF0F0F0F0, 36), (0x7FFFFFFF, 1), (0, 0)]
    T = []
    for op in range(10):
        for a, b in vec + [(rnd.getrandbits(32), rnd.getrandbits(32)) for _ in range(2)]:
            T.append((op, a, b, ops[op](a, b) & M32))
    n = len(T)
    v = '\n'.join("    A[%d] = {4'd%d, %s, %s, %s};" % (i, t[0], hexw(t[1]), hexw(t[2]), hexw(t[3])) for i, t in enumerate(T))
    return f"""module tb;
  reg [3:0] ctl; reg [31:0] a, b; wire [31:0] y;
  reg [99:0] A [0:{n - 1}]; reg [31:0] e; integer i, errors = 0;
  reg [8*4-1:0] nm [0:9];
  rv_alu dut (.a(a), .b(b), .ctl(ctl), .y(y));
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    nm[0]="add"; nm[1]="sub"; nm[2]="and"; nm[3]="or"; nm[4]="xor"; nm[5]="slt"; nm[6]="sltu"; nm[7]="sll"; nm[8]="srl"; nm[9]="sra";
{v}
    for (i = 0; i < {n}; i = i + 1) begin
      {{ctl, a, b, e}} = A[i]; #5;
      if (y !== e) begin errors = errors + 1; if (errors <= 8) $display("%0s 0x%08h, 0x%08h = 0x%08h  <-- expected 0x%08h", nm[ctl], a, b, y, e); end
    end
    if (errors == 0) $display("PASS: all {n} ALU results are right (10 operations)");
    else $display("FAIL: %0d of {n} ALU results are wrong", errors);
    $finish;
  end
endmodule
"""


# ------------------------------------------------------------------ 5. register file
RFX_BAD = C.RF
RFX_BAD = once(RFX_BAD, "always @(posedge clk) if (we && a3 != 5'd0) r[a3] <= wd;", "always @(posedge clk) if (we) r[a3] <= wd;")
RFX_BAD = once(RFX_BAD, "assign rd1 = (a1 != 5'd0) ? r[a1] : 32'b0;", "assign rd1 = r[a1];")
RFX_BAD = once(RFX_BAD, "assign rd2 = (a2 != 5'd0) ? r[a2] : 32'b0;", "assign rd2 = r[a1];")
RFX_BAD = RFX_BAD.replace("// Register file:", "// TODO: x0 must always read as 0 and ignore writes, and port 2 must read register a2.\n// Register file:")
RF_TB = """module tb;
  reg clk = 0, we = 0; reg [4:0] a1 = 0, a2 = 0, a3 = 0; reg [31:0] wd = 0; wire [31:0] rd1, rd2;
  integer i, errors = 0;
  rv_regfile dut (.clk(clk), .we(we), .a1(a1), .a2(a2), .a3(a3), .wd(wd), .rd1(rd1), .rd2(rd2));
  always #5 clk = ~clk;
  task write_reg(input [4:0] r, input [31:0] v, input en); begin
    @(negedge clk); we = en; a3 = r; wd = v; @(negedge clk); we = 0; end endtask
  task expect_rd(input [4:0] r1, r2, input [31:0] e1, e2, input [255:0] what); begin
    a1 = r1; a2 = r2; #1;
    if (rd1 === e1 && rd2 === e2) $display("%0s ok", what);
    else begin errors = errors + 1; $display("%0s  <-- read x%0d = 0x%08h (expected 0x%08h), x%0d = 0x%08h (expected 0x%08h)", what, r1, rd1, e1, r2, rd2, e2); end
  end endtask
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    write_reg(5'd1, 32'h11111111, 1);
    write_reg(5'd2, 32'h22222222, 1);
    write_reg(5'd31, 32'hDEADBEEF, 1);
    expect_rd(5'd1, 5'd2, 32'h11111111, 32'h22222222, "two different registers, same time");
    expect_rd(5'd31, 5'd1, 32'hDEADBEEF, 32'h11111111, "port 1 and port 2 are independent");
    write_reg(5'd0, 32'hFFFFFFFF, 1);
    expect_rd(5'd0, 5'd0, 32'h0, 32'h0, "x0 ignores writes and reads 0");
    write_reg(5'd2, 32'h99999999, 0);
    expect_rd(5'd2, 5'd1, 32'h22222222, 32'h11111111, "we = 0 writes nothing");
    write_reg(5'd7, 32'hCAFE0007, 1);
    expect_rd(5'd0, 5'd7, 32'h0, 32'hCAFE0007, "x0 on port 1, x7 on port 2");
    expect_rd(5'd7, 5'd0, 32'hCAFE0007, 32'h0, "x7 on port 1, x0 on port 2");
    if (errors == 0) $display("PASS: register file behaves like x0..x31 of RISC-V");
    else $display("FAIL: %0d checks failed", errors);
    $finish;
  end
endmodule
"""

# ------------------------------------------------------------------ 6. branch comparator
BR_BAD = C.BRCMP
BR_BAD = once(BR_BAD, "3'b101: taken = ($signed(a) >= $signed(b));  // bge", "3'b101: taken = (a >= b);                    // bge")
BR_BAD = once(BR_BAD, "3'b110: taken = (a <  b);                    // bltu", "3'b110: taken = ($signed(a) <  $signed(b));  // bltu")
BR_BAD = BR_BAD.replace("// Branch comparator:", "// TODO: bge and bltu mix up signed and unsigned compares.\n// Branch comparator:")


def br_tb():
    pairs = [(5, 5), (5, 6), (6, 5), (0xFFFFFFFB, 3), (3, 0xFFFFFFFB), (0xFFFFFFFB, 0xFFFFFFFC), (0x80000000, 0x7FFFFFFF), (0, 0xFFFFFFFF)]
    names = {0: 'beq', 1: 'bne', 4: 'blt', 5: 'bge', 6: 'bltu', 7: 'bgeu'}
    f = {0: lambda a, b: a == b, 1: lambda a, b: a != b, 4: lambda a, b: s32(a) < s32(b), 5: lambda a, b: s32(a) >= s32(b), 6: lambda a, b: a < b, 7: lambda a, b: a >= b}
    T = [(f3, a, b, int(f[f3](a, b))) for f3 in names for a, b in pairs]
    n = len(T)
    v = '\n'.join("    A[%d] = {3'd%d, %s, %s, 1'b%d};" % (i, t[0], hexw(t[1]), hexw(t[2]), t[3]) for i, t in enumerate(T))
    return f"""module tb;
  reg [2:0] funct3; reg [31:0] a, b; wire taken; reg e;
  reg [67:0] A [0:{n - 1}]; integer i, errors = 0;
  rv_brcmp dut (.a(a), .b(b), .funct3(funct3), .taken(taken));
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
{v}
    for (i = 0; i < {n}; i = i + 1) begin
      {{funct3, a, b, e}} = A[i]; #5;
      if (taken !== e) begin errors = errors + 1; if (errors <= 8) $display("funct3=%b a=0x%08h b=0x%08h  taken=%b <-- expected %b", funct3, a, b, taken, e); end
    end
    if (errors == 0) $display("PASS: all six branch conditions are right ({n} cases)");
    else $display("FAIL: %0d of {n} cases are wrong", errors);
    $finish;
  end
endmodule
"""


# ------------------------------------------------------------------ 7. load/store unit
LSU_SOL = """// Load / store unit between the core and a 32-bit wide memory.
// funct3: 000 byte, 001 half, 010 word, 100 byte unsigned, 101 half unsigned.
// be = byte enables of a store, sdata = store data placed on the right lanes, lval = loaded value for the register.
module rv_lsu (input [2:0] funct3, input [31:0] addr, wdata, rword,
               output reg [3:0] be, output reg [31:0] sdata, output reg [31:0] lval);
  wire [1:0] a = addr[1:0];
  wire [7:0]  b = rword >> {a, 3'b000};
  wire [15:0] h = a[1] ? rword[31:16] : rword[15:0];
  always @* begin
    case (funct3[1:0])
      2'b00:   begin be = 4'b0001 << a;                      sdata = {4{wdata[7:0]}};  end   // sb
      2'b01:   begin be = a[1] ? 4'b1100 : 4'b0011;          sdata = {2{wdata[15:0]}}; end   // sh
      default: begin be = 4'b1111;                           sdata = wdata;            end   // sw
    endcase
    case (funct3)
      3'b000: lval = {{24{b[7]}}, b};       // lb
      3'b001: lval = {{16{h[15]}}, h};      // lh
      3'b010: lval = rword;                 // lw
      3'b100: lval = {24'b0, b};            // lbu
      3'b101: lval = {16'b0, h};            // lhu
      default: lval = 32'b0;
    endcase
  end
endmodule
"""
LSU_BAD = LSU_SOL
LSU_BAD = once(LSU_BAD, "2'b00:   begin be = 4'b0001 << a;                      sdata", "2'b00:   begin be = 4'b0001;                           sdata")
LSU_BAD = once(LSU_BAD, "3'b000: lval = {{24{b[7]}}, b};       // lb", "3'b000: lval = {24'b0, b};            // lb")
LSU_BAD = once(LSU_BAD, "wire [15:0] h = a[1] ? rword[31:16] : rword[15:0];", "wire [15:0] h = a[0] ? rword[31:16] : rword[15:0];")
LSU_BAD = LSU_BAD.replace("// Load / store unit", "// TODO: sb writes the wrong byte lane, lb does not sign-extend, and lh picks the wrong half.\n// Load / store unit")


def lsu_tb():
    word = 0x80C3A5F1
    T = []
    for f3, nm in ((0, 'lb'), (4, 'lbu'), (1, 'lh'), (5, 'lhu'), (2, 'lw')):
        for a in (0, 1, 2, 3):
            if f3 in (1, 5) and a & 1: continue
            if f3 == 2 and a: continue
            sh = a * 8
            if f3 == 0: e = sext(word >> sh, 8) & M32
            elif f3 == 4: e = (word >> sh) & 0xFF
            elif f3 == 1: e = sext(word >> sh, 16) & M32
            elif f3 == 5: e = (word >> sh) & 0xFFFF
            else: e = word
            T.append((f3, a, e, nm))
    S = []
    for f3, nm in ((0, 'sb'), (1, 'sh'), (2, 'sw')):
        for a in (0, 1, 2, 3):
            if f3 == 1 and a & 1: continue
            if f3 == 2 and a: continue
            be = {0: 1 << a, 1: (0xC if a & 2 else 0x3), 2: 0xF}[f3]
            S.append((f3, a, be, nm))
    nl, ns = len(T), len(S)
    v = '\n'.join("    L[%d] = {3'd%d, 2'd%d, %s}; LN[%d] = \"%s\";" % (i, t[0], t[1], hexw(t[2]), i, t[3]) for i, t in enumerate(T))
    s = '\n'.join("    S[%d] = {3'd%d, 2'd%d, 4'd%d}; SN[%d] = \"%s\";" % (i, t[0], t[1], t[2], i, t[3]) for i, t in enumerate(S))
    return f"""module tb;
  reg [2:0] funct3; reg [31:0] addr, wdata, rword; wire [3:0] be; wire [31:0] sdata, lval;
  reg [36:0] L [0:{nl - 1}]; reg [8*4-1:0] LN [0:{nl - 1}];
  reg [8:0] S [0:{ns - 1}]; reg [8*4-1:0] SN [0:{ns - 1}];
  reg [31:0] e; reg [3:0] ebe; reg [2:0] f3; reg [1:0] a2; integer i, errors = 0;
  rv_lsu dut (.funct3(funct3), .addr(addr), .wdata(wdata), .rword(rword), .be(be), .sdata(sdata), .lval(lval));
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
{v}
{s}
    rword = 32'h{word:08x}; wdata = 32'hA1B2C3D4;
    for (i = 0; i < {nl}; i = i + 1) begin
      {{f3, a2, e}} = L[i]; funct3 = f3; addr = {{30'd0, a2}}; #5;
      if (lval === e) $display("%0s at byte %0d -> 0x%08h ok", LN[i], a2, lval);
      else begin errors = errors + 1; $display("%0s at byte %0d -> 0x%08h  <-- expected 0x%08h", LN[i], a2, lval, e); end
    end
    for (i = 0; i < {ns}; i = i + 1) begin
      {{f3, a2, ebe}} = S[i]; funct3 = f3; addr = {{30'd0, a2}}; #5;
      if (be === ebe) begin
        // the data must appear on every enabled lane: for sb the byte repeats, for sh the half repeats
        if (f3[1:0] == 2'b00 && sdata === {{4{{wdata[7:0]}}}}) $display("%0s at byte %0d -> be=%b ok", SN[i], a2, be);
        else if (f3[1:0] == 2'b01 && sdata === {{2{{wdata[15:0]}}}}) $display("%0s at byte %0d -> be=%b ok", SN[i], a2, be);
        else if (f3[1:0] == 2'b10 && sdata === wdata) $display("%0s at byte %0d -> be=%b ok", SN[i], a2, be);
        else begin errors = errors + 1; $display("%0s at byte %0d -> store data 0x%08h is on the wrong lanes", SN[i], a2, sdata); end
      end else begin errors = errors + 1; $display("%0s at byte %0d -> be=%b  <-- expected %b", SN[i], a2, be, ebe); end
    end
    if (errors == 0) $display("PASS: loads sign/zero-extend and stores hit the right byte lanes");
    else $display("FAIL: %0d checks failed", errors);
    $finish;
  end
endmodule
"""


QUIZ = {}

LABS = [
dict(id="rv-fields", title="Instruction field detective",
 problem="Every RISC-V instruction is one 32-bit word, cut into fields at fixed bit positions. This decoder was written from memory and four things are wrong: two register fields, the funct7 width and one instruction format.",
 tasks=["Look at the format table: where do rs1, rs2, rd, funct3 and funct7 sit in the word?", "Fix the field slices in rv_fields and the format of the missing opcode.", "Run: the testbench decodes 12 real instructions and prints which field is wrong."],
 learn="RISC-V keeps rs1, rs2 and rd in the same bit positions in every format, so the register file can be read before the instruction is fully decoded. funct7 is a 7-bit field: its bit 5 separates add from sub and srl from sra.",
 html=FMT_TABLE, design=FIELDS_BAD, sol=FIELDS_SOL, tb=fields_tb(),
 quiz=[dict(q="Which bits of the instruction word hold rs1?", options=["[11:7]", "[19:15]", "[24:20]", "[31:25]"], answer=1, explain="rs1 is bits 19:15, rs2 is 24:20 and rd is 11:7, in every format that has them."),
       dict(q="Why does RISC-V keep rs1 and rs2 at the same position in all formats?", options=["To save opcode space", "The register file can be read in parallel with decoding", "Because immediates need them", "So branches are faster to encode"], answer=1, explain="Fixed field positions let the hardware start reading the register file before it knows the instruction type.")]),

dict(id="rv-enc", title="Assemble by hand",
 problem="An assembler turns add x5, x6, x7 into a 32-bit word. This module builds the word from fields and an immediate. R, I, U and J words are right but the S-type and B-type words have the immediate pieces in the wrong places.",
 tasks=["Read the S and B rows of the format table: the immediate is split into pieces.", "Fix the S-type and B-type concatenations in rv_enc.", "Run: 12 instructions are checked against known machine code."],
 learn="The S, B and J immediates are scattered so that rs1, rs2 and the sign bit stay in the same places in every format. That is why the hardware immediate generator looks odd, and why an assembler has to reorder the bits.",
 html=FMT_TABLE, design=ENC_BAD, sol=ENC_SOL, tb=enc_tb(),
 quiz=[dict(q="In a B-type instruction, which immediate bit sits at instruction bit 7?", options=["imm[0]", "imm[4]", "imm[11]", "imm[12]"], answer=2, explain="B-type packs imm[4:1] in bits 11:8 and imm[11] in bit 7; imm[0] is always 0 and is not stored."),
       dict(q="Why is imm[0] missing from the branch and jump formats?", options=["Instructions are 2-byte or 4-byte aligned, so bit 0 is always 0", "It is used as the sign", "It is reserved for the compressed extension flag", "The offset is stored in words"], answer=0, explain="Targets are at least 2-byte aligned, so the lowest bit carries no information.")]),

dict(id="rv-imm", title="Immediate generator",
 problem="The immediate generator pulls the constant out of an instruction and sign-extends it. I, S and U types work; the B-type (branch) and J-type (jal) immediates have their bits in the wrong order.",
 tasks=["For B-type write the immediate as {sign, imm[11], imm[10:5], imm[4:1], 0} and find each piece in the instruction.", "Do the same for J-type: {sign, imm[19:12], imm[11], imm[10:1], 0}.", "Run: 14 real instructions (positive, negative and large offsets) are checked."],
 learn="The sign bit is always instruction bit 31, so sign extension can start before the instruction is decoded. Branch and jump offsets count bytes from the address of the branch itself.",
 html=FMT_TABLE, design=IMM_BAD, sol=C.IMM, tb=imm_tb(),
 quiz=[dict(q="Which instruction bit is the sign bit of every immediate?", options=["Bit 0", "Bit 7", "Bit 20", "Bit 31"], answer=3, explain="Bit 31 is the sign for I, S, B, U and J immediates, so the extender needs no decode for it."),
       dict(q="How far can a conditional branch reach (B-type, 13-bit signed offset)?", options=["About +-4 KiB", "About +-1 MiB", "About +-64 KiB", "The whole 32-bit space"], answer=0, explain="A 13-bit signed byte offset reaches -4096 to +4094 bytes. jal has 21 bits and reaches about +-1 MiB.")]),

dict(id="rv-alu", title="The ALU: three wrong operations",
 problem="The ALU of a RISC-V core does ten operations. This one has three bugs: subtraction is backwards, sltu compares as signed numbers and sra shifts in zeros instead of copies of the sign bit.",
 tasks=["Check each operation against the table of alucontrol codes in the comments.", "Fix sub, sltu and sra. Remember sra must keep the sign: use $signed and >>>.", "Run: every operation is tested with normal, negative and corner values."],
 learn="Signed and unsigned compares differ only in how the top bit is read: 0xFFFFFFFB is -5 for slt but a huge number for sltu. Shift amounts use only the low 5 bits of b.",
 design=ALU_BAD, sol=C.ALU, tb=alu_tb(),
 quiz=[dict(q="What is srai of 0xFFFFFFF7 (-9) by 1?", options=["0x7FFFFFFB", "0xFFFFFFFB (-5)", "0xFFFFFFFC (-4)", "0x00000000"], answer=1, explain="Arithmetic right shift keeps the sign and rounds toward minus infinity: -9 >> 1 = -5."),
       dict(q="sltu x1, x2, x3 with x2 = 5 and x3 = 0xFFFFFFF7. What is x1?", options=["0", "1", "-1", "5"], answer=1, explain="Unsigned, 0xFFFFFFF7 is a very large number, so 5 < it is true.")]),

dict(id="rv-regfile", title="Register file and x0",
 problem="The register file has two read ports and one write port, and register x0 is wired to zero. This one lets x0 be written and port 2 reads the wrong register.",
 tasks=["Make writes to x0 do nothing.", "Make both read ports return 0 for x0.", "Make read port 2 use address a2. Run: simultaneous reads, a disabled write and x0 are all checked."],
 learn="x0 is not a stored register: it is a constant. Hardwiring zero gives the ISA free moves (addi x1, x2, 0), compares against zero and discarding a result (jal x0).",
 design=RFX_BAD, sol=C.RF, tb=RF_TB,
 quiz=[dict(q="What does addi x0, x5, 100 do?", options=["Writes 100 into x0", "Nothing: the write to x0 is discarded", "Raises an exception", "Sets a flag"], answer=1, explain="x0 always reads 0 and writes are ignored, which makes it a handy sink."),
       dict(q="How many read ports does the register file need for one instruction per cycle?", options=["One", "Two", "Three", "Four"], answer=1, explain="Instructions read up to two source registers (rs1, rs2) and write at most one.")]),

dict(id="rv-branch", title="Branch comparator",
 problem="Six branch instructions share one comparator: beq, bne, blt, bge, bltu and bgeu. Two of them mix up signed and unsigned compares.",
 tasks=["Find the two wrong lines: bge is signed, bltu is unsigned.", "Fix them with $signed(...) or plain compares.", "Run: all six conditions are tested with equal, signed-negative and unsigned-large operands."],
 learn="RISC-V has no flags register. Each branch compares its two registers directly, so the hardware needs both a signed and an unsigned less-than.",
 design=BR_BAD, sol=C.BRCMP, tb=br_tb(),
 quiz=[dict(q="blt x1, x2 with x1 = -5 and x2 = 3: taken?", options=["Yes", "No"], answer=0, explain="Signed: -5 < 3. With bltu the same bits would be 0xFFFFFFFB > 3 and the branch would not be taken."),
       dict(q="Does RISC-V have condition-code flags (zero, carry, overflow)?", options=["Yes, in a status register", "No: branches compare registers directly", "Only for unsigned compares", "Only in the M extension"], answer=1, explain="That is a deliberate RISC-V choice: no flags, no flag hazards.")]),

dict(id="rv-lsu", title="Bytes and halves: lb, lh, sb, sh",
 problem="Memory is 32 bits wide but the ISA can load and store single bytes and halfwords. The load/store unit must pick the right lane, sign- or zero-extend, and drive the right byte enables for stores.",
 tasks=["sb must enable only the lane addr[1:0] points to.", "lb must sign-extend the byte; lbu must zero-extend it.", "lh must choose the upper half when addr[1] is set. Run: all lane and extension combinations are checked."],
 learn="Little-endian: the byte at the lowest address is the least significant byte of the word. A store repeats the data on all lanes and only the byte enables decide what is written.",
 design=LSU_BAD, sol=LSU_SOL, tb=lsu_tb(),
 quiz=[dict(q="A word 0x80C3A5F1 sits at address 0. What does lb return from address 3?", options=["0x00000080", "0xFFFFFF80", "0xFFFFFFF1", "0x000000F1"], answer=1, explain="Byte 3 is 0x80 (little-endian) and lb sign-extends it to 0xFFFFFF80."),
       dict(q="Which byte-enable pattern does sb to address 6 use (word at address 4)?", options=["4'b0001", "4'b0100", "4'b0010", "4'b1000"], answer=1, explain="Address 6 has addr[1:0] = 2, so lane 2: be = 4'b0100.")]),
]
