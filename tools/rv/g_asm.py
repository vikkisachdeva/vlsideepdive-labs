from rvlib import *
import cores as C
from g_isa import once

G = ("rv-asm", "RISC-V assembly programs")

ASMLIB = """
  // ===================================================================================
  //  The "assembler": every task below turns one instruction into a 32-bit word. Do not edit.
  //  Operand order is the same as in assembly: ADDI(rd, rs1, imm)  SW(rs2, rs1, offset)  BNE(rs1, rs2, label)
  // ===================================================================================
  task emit(input [31:0] w); begin rom[n] = w; n = n + 1; end endtask
  task R3(input [6:0] f7, input [4:0] rs2, rs1, input [2:0] f3, input [4:0] rd); emit({f7, rs2, rs1, f3, rd, 7'b0110011}); endtask
  task I3(input [11:0] imm, input [4:0] rs1, input [2:0] f3, input [4:0] rd, input [6:0] op); emit({imm, rs1, f3, rd, op}); endtask
  task ADD  (input [4:0] rd, rs1, rs2); R3(7'h00, rs2, rs1, 3'b000, rd); endtask
  task SUB  (input [4:0] rd, rs1, rs2); R3(7'h20, rs2, rs1, 3'b000, rd); endtask
  task AND  (input [4:0] rd, rs1, rs2); R3(7'h00, rs2, rs1, 3'b111, rd); endtask
  task OR   (input [4:0] rd, rs1, rs2); R3(7'h00, rs2, rs1, 3'b110, rd); endtask
  task XOR  (input [4:0] rd, rs1, rs2); R3(7'h00, rs2, rs1, 3'b100, rd); endtask
  task SLT  (input [4:0] rd, rs1, rs2); R3(7'h00, rs2, rs1, 3'b010, rd); endtask
  task ADDI (input [4:0] rd, rs1, input [11:0] imm); I3(imm, rs1, 3'b000, rd, 7'b0010011); endtask
  task ANDI (input [4:0] rd, rs1, input [11:0] imm); I3(imm, rs1, 3'b111, rd, 7'b0010011); endtask
  task ORI  (input [4:0] rd, rs1, input [11:0] imm); I3(imm, rs1, 3'b110, rd, 7'b0010011); endtask
  task SLTIU(input [4:0] rd, rs1, input [11:0] imm); I3(imm, rs1, 3'b011, rd, 7'b0010011); endtask
  task SLLI (input [4:0] rd, rs1, input [4:0] sh);   I3({7'h00, sh}, rs1, 3'b001, rd, 7'b0010011); endtask
  task SRLI (input [4:0] rd, rs1, input [4:0] sh);   I3({7'h00, sh}, rs1, 3'b101, rd, 7'b0010011); endtask
  task LW   (input [4:0] rd, rs1, input [11:0] imm); I3(imm, rs1, 3'b010, rd, 7'b0000011); endtask
  task JALR (input [4:0] rd, rs1, input [11:0] imm); I3(imm, rs1, 3'b000, rd, 7'b1100111); endtask
  task SW   (input [4:0] rs2, rs1, input [11:0] imm); emit({imm[11:5], rs2, rs1, 3'b010, imm[4:0], 7'b0100011}); endtask
  task B3(input [4:0] rs1, rs2, input [2:0] f3, input integer target); reg [31:0] o; begin
    o = (target - n) * 4; emit({o[12], o[10:5], rs2, rs1, f3, o[4:1], o[11], 7'b1100011}); end endtask
  task BEQ (input [4:0] rs1, rs2, input integer target); B3(rs1, rs2, 3'b000, target); endtask
  task BNE (input [4:0] rs1, rs2, input integer target); B3(rs1, rs2, 3'b001, target); endtask
  task BLT (input [4:0] rs1, rs2, input integer target); B3(rs1, rs2, 3'b100, target); endtask
  task BGE (input [4:0] rs1, rs2, input integer target); B3(rs1, rs2, 3'b101, target); endtask
  task JAL (input [4:0] rd, input integer target); reg [31:0] o; begin
    o = (target - n) * 4; emit({o[20], o[10:1], o[11], o[19:12], rd, 7'b1101111}); end endtask
  task HALT; JAL(zero, n); endtask                 // jump to itself: the program stops here
  // two passes: the first pass learns where the labels are, the second emits the right branch offsets
  integer k;
  initial begin
    for (k = 0; k < 64; k = k + 1) rom[k] = 32'h00000013;
    n = 0; code; n = 0; code;
  end
endmodule
"""

HEAD = """module rv_prog;
  reg [31:0] rom [0:63];
  integer n = 0;
  // register names
  localparam zero = 5'd0, ra = 5'd1, sp = 5'd2, t0 = 5'd5, t1 = 5'd6, t2 = 5'd7, s0 = 5'd8, s1 = 5'd9,
             a0 = 5'd10, a1 = 5'd11, a2 = 5'd12, a3 = 5'd13, a4 = 5'd14, a5 = 5'd15, t3 = 5'd28;
"""

TIPS = """<table class="mm"><tr><th>Task</th><th>What it emits</th></tr>
<tr><td>ADDI(rd, rs1, imm)</td><td>rd = rs1 + imm</td></tr>
<tr><td>ADD / SUB(rd, rs1, rs2)</td><td>rd = rs1 +/- rs2</td></tr>
<tr><td>LW(rd, rs1, off) / SW(rs2, rs1, off)</td><td>rd = mem[rs1 + off] / mem[rs1 + off] = rs2</td></tr>
<tr><td>BEQ BNE BLT BGE(rs1, rs2, label)</td><td>branch to a label (an integer you set with <code>L_x = n;</code>)</td></tr>
<tr><td>JAL(rd, label) / JALR(rd, rs1, off)</td><td>jump and link / jump to a register (return = JALR(zero, ra, 0))</td></tr>
<tr><td>SLTIU, SLLI, SRLI, AND, OR, XOR, SLT, ANDI, ORI</td><td>the usual ones; HALT stops the program</td></tr></table>"""

CPU = '\n'.join([C.IMM, C.ALU, C.RF, C.BRCMP, C.MAINDEC, C.ALUDEC, C.SC_TOP])


def asm_tb(tests, cycles, extra_regs_clear=True):
    """tests: list of (label, {addr: value}, {addr: expected})"""
    blocks = []
    for lab, init, exp in tests:
        s = ["    // " + lab, "    for (j = 0; j < 256; j = j + 1) dmem[j] = 32'b0;"]
        for a, v in init.items(): s.append("    dmem[%d] = %s;" % (a // 4, hexw(v)))
        s.append("    run_cpu;")
        for a, v in exp.items(): s.append("    chk(%d, %s, \"%s\");" % (a // 4, hexw(v), ("%s: mem[0x%03x]" % (lab, a))[:60].ljust(40)))
        blocks.append('\n'.join(s))
    return CPU + f"""
module tb;
  reg clk = 0, reset = 1;
  reg [31:0] imem [0:255]; reg [31:0] dmem [0:255];
  wire [31:0] pc, instr, aluout, writedata, readdata; wire memwrite;
  assign instr = imem[pc[9:2]];
  assign readdata = dmem[aluout[9:2]];
  always @(posedge clk) if (memwrite) dmem[aluout[9:2]] <= writedata;
  rv_sc cpu (.clk(clk), .reset(reset), .pc(pc), .instr(instr), .memwrite(memwrite), .aluout(aluout), .writedata(writedata), .readdata(readdata));
  rv_prog prog ();                     // your program, assembled at time 0
  always #5 clk = ~clk;
  integer j, k, errors = 0, checks = 0;
  task run_cpu; begin
    for (k = 1; k < 32; k = k + 1) cpu.rf.r[k] = 32'b0;
    reset = 1; repeat (3) @(posedge clk); #1 reset = 0;
    repeat ({cycles}) @(posedge clk); #1;
  end endtask
  task chk(input integer w, input [31:0] e, input [8*40-1:0] what); begin
    checks = checks + 1;
    if (dmem[w] === e) $display("%0s = %0d ok", what, $signed(dmem[w]));
    else begin errors = errors + 1; $display("%0s = %0d  <-- expected %0d", what, $signed(dmem[w]), $signed(e)); end
  end endtask
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    #1;
    for (j = 0; j < 64; j = j + 1) imem[j] = prog.rom[j];
    for (j = 64; j < 256; j = j + 1) imem[j] = 32'h00000013;
{chr(10).join(blocks)}
    if (errors == 0) $display("PASS: your program gave the right answer in all %0d checks", checks);
    else $display("FAIL: %0d of %0d checks are wrong", errors, checks);
    $finish;
  end
endmodule
"""


DIV9_SOL = HEAD + """  integer L_loop, L_done;
  task code; begin
    LW   (a0, zero, 12'h200);       // a0 = input value
    ADDI (t0, zero, 9);             // t0 = 9
    L_loop = n;
    BLT  (a0, t0, L_done);          // fewer than 9 left: stop subtracting
    SUB  (a0, a0, t0);              // a0 = a0 - 9
    JAL  (zero, L_loop);
    L_done = n;
    SLTIU(a1, a0, 1);               // a1 = 1 if the remainder is 0, else 0
    SW   (a1, zero, 12'h204);       // result goes to 0x204
    HALT;
  end endtask
""" + ASMLIB
DIV9_BAD = once(DIV9_SOL, """    L_loop = n;
    BLT  (a0, t0, L_done);          // fewer than 9 left: stop subtracting
    SUB  (a0, a0, t0);              // a0 = a0 - 9
    JAL  (zero, L_loop);
    L_done = n;
""", """    // TODO: repeated subtraction. While a0 >= 9, subtract 9. Use a label (L_loop = n;) and BLT / SUB / JAL.
    //       When the loop ends, a0 is the remainder of the division by 9.
    L_loop = n;
    L_done = n;
""")
DIV9_TESTS = [("div9(%d)" % v, {0x200: v}, {0x204: int(v % 9 == 0)}) for v in (9, 18, 7, 81, 80, 90, 1, 99, 100)]

SUM_SOL = HEAD + """  integer L_loop, L_done;
  task code; begin
    LW   (a0, zero, 12'h200);       // a0 = n, the number of elements
    ADDI (a1, zero, 12'h300);       // a1 = pointer to the array at 0x300
    ADDI (a2, zero, 0);             // a2 = sum
    L_loop = n;
    BEQ  (a0, zero, L_done);        // no elements left?
    LW   (t0, a1, 0);               // t0 = *ptr
    ADD  (a2, a2, t0);              // sum += t0
    ADDI (a1, a1, 4);               // ptr += 4 bytes
    ADDI (a0, a0, -1);              // n--
    JAL  (zero, L_loop);
    L_done = n;
    SW   (a2, zero, 12'h204);       // result goes to 0x204
    HALT;
  end endtask
""" + ASMLIB
SUM_BAD = once(SUM_SOL, """    ADD  (a2, a2, t0);              // sum += t0
    ADDI (a1, a1, 4);               // ptr += 4 bytes
""", """    // TODO: add t0 to the sum (a2) and move the pointer (a1) to the next word
""")
SUM_TESTS = []
for name, arr in (("5 numbers", [3, -4, 10, 7, 100]), ("one number", [42]), ("empty array", []), ("8 numbers", [1, 2, 3, 4, 5, 6, 7, 8])):
    init = {0x200: len(arr)}
    for i, v in enumerate(arr): init[0x300 + 4 * i] = v & M32
    SUM_TESTS.append(("sum of " + name, init, {0x204: sum(arr) & M32}))

GCD_SOL = HEAD + """  integer L_gcd, L_loop, L_less, L_ret;
  task code; begin
    // ---- main: gcd(a, b) with a at 0x200 and b at 0x204
    LW   (a0, zero, 12'h200);
    LW   (a1, zero, 12'h204);
    ADDI (s0, zero, 12'h55);        // s0 is a SAVED register: the callee must give it back unchanged
    ADDI (sp, zero, 12'h3F0);       // stack pointer
    JAL  (ra, L_gcd);               // call gcd
    SW   (a0, zero, 12'h208);       // gcd result
    SW   (s0, zero, 12'h20C);       // s0 must still be 0x55
    SW   (sp, zero, 12'h210);       // sp must be back at 0x3F0
    HALT;
    // ---- unsigned int gcd(unsigned a, unsigned b): Euclid by repeated subtraction
    L_gcd = n;
    ADDI (sp, sp, -16);             // prologue: make room on the stack
    SW   (s0, sp, 12);              // save s0
    ADDI (s0, zero, 0);             // s0 counts the subtractions (we use a saved register on purpose)
    L_loop = n;
    BEQ  (a0, a1, L_ret);           // a == b: done, the answer is in a0
    BLT  (a0, a1, L_less);
    SUB  (a0, a0, a1);              // a > b: a = a - b
    ADDI (s0, s0, 1);
    JAL  (zero, L_loop);
    L_less = n;
    SUB  (a1, a1, a0);              // a < b: b = b - a
    ADDI (s0, s0, 1);
    JAL  (zero, L_loop);
    L_ret = n;
    LW   (s0, sp, 12);              // restore s0
    ADDI (sp, sp, 16);              // epilogue: free the stack frame
    JALR (zero, ra, 0);             // return
  end endtask
""" + ASMLIB
GCD_BAD = once(GCD_SOL, "    SW   (s0, sp, 12);              // save s0\n", "    // TODO: save s0 on the stack (SW) before it is used ...\n")
GCD_BAD = once(GCD_BAD, "    LW   (s0, sp, 12);              // restore s0\n", "    // TODO: ... and restore it (LW) before returning\n")
from math import gcd as _g
GCD_TESTS = []
for a, b in ((25, 15), (64, 96), (71, 9), (12, 12), (1, 7)):
    GCD_TESTS.append(("gcd(%d,%d)" % (a, b), {0x200: a, 0x204: b}, {0x208: _g(a, b), 0x20C: 0x55, 0x210: 0x3F0}))

SORT_SOL = HEAD + """  integer L_outer, L_inner, L_noswap, L_endinner;
  task code; begin
    LW   (a0, zero, 12'h200);       // a0 = n elements
    ADDI (a1, zero, 12'h300);       // a1 = base of the array
    L_outer = n;
    ADDI (t0, zero, 0);             // t0 = swapped flag = 0
    ADDI (t1, zero, 1);             // t1 = i = 1
    L_inner = n;
    BGE  (t1, a0, L_endinner);      // i >= n: this pass is finished
    SLLI (t2, t1, 2);               // t2 = 4 * i
    ADD  (t2, t2, a1);              // t2 = &a[i]
    LW   (a2, t2, -4);              // a2 = a[i-1]
    LW   (a3, t2, 0);               // a3 = a[i]
    BGE  (a3, a2, L_noswap);        // already in order (signed compare)
    SW   (a3, t2, -4);              // a[i-1] = a3
    SW   (a2, t2, 0);               // a[i]   = a2
    ADDI (t0, zero, 1);             // swapped = 1
    L_noswap = n;
    ADDI (t1, t1, 1);               // i++
    JAL  (zero, L_inner);
    L_endinner = n;
    BNE  (t0, zero, L_outer);       // something moved: do another pass
    HALT;
  end endtask
""" + ASMLIB
SORT_BAD = once(SORT_SOL, """    SW   (a3, t2, -4);              // a[i-1] = a3
    SW   (a2, t2, 0);               // a[i]   = a2
    ADDI (t0, zero, 1);             // swapped = 1
""", """    // TODO: swap the two elements: store a3 where a2 was and a2 where a3 was,
    //       then set t0 = 1 so that another pass is done
""")
SORT_TESTS = []
for name, arr in (("mixed numbers", [5, 2, 9, -3, 7, 0]), ("already sorted", [1, 2, 3, 4, 5, 6]), ("reverse order", [60, 50, 40, 30, 20, 10]), ("negative numbers", [-1, -50, 4, -7, 0, 3])):
    init = {0x200: 6}
    for i, v in enumerate(arr): init[0x300 + 4 * i] = v & M32
    srt = sorted(arr)
    SORT_TESTS.append(("sort " + name, init, {0x300 + 4 * i: v & M32 for i, v in enumerate(srt)}))

LABS = [
dict(id="rv-asm-div9", title="Assembly: divisible by 9?",
 problem="Write your first RISC-V program. Read a number from address 0x200, decide whether it is divisible by 9 using only repeated subtraction, and store 1 (yes) or 0 (no) at 0x204. The program is written with tasks that emit one instruction each, then runs on a real RV32I core in the testbench.",
 tasks=["Look at the program: it loads the number, puts 9 in t0 and stores the result. The loop is missing.", "Add the loop: a label, BLT (stop when a0 < 9), SUB, JAL back.", "Run: nine different inputs are tried. Open the waveform to watch a0 count down."],
 learn="Without a divide instruction, repeated subtraction gives the remainder. Labels are just instruction addresses; branches and jumps store the distance to them.",
 html=TIPS, design=DIV9_BAD, sol=DIV9_SOL, tb=asm_tb(DIV9_TESTS, 500),
 quiz=[dict(q="Which RISC-V instruction does an unconditional jump?", options=["j is not an instruction: it is jal x0, label", "jmp", "b", "goto"], answer=0, explain="The assembler pseudo-instruction j label is jal x0, label: jump and throw the return address away."),
       dict(q="Why does the loop use BLT before SUB?", options=["To avoid going below zero in the unsigned remainder", "BLT is faster than SUB", "SUB cannot take a negative result", "To set the carry flag"], answer=0, explain="You stop as soon as fewer than 9 are left; the leftover is the remainder.")]),

dict(id="rv-asm-sum", title="Assembly: sum an array",
 problem="Sum n words that start at address 0x300 (n is at 0x200) and store the sum at 0x204. This is the classic pointer loop: load, add, advance the pointer, count down.",
 tasks=["Study the loop: BEQ exits when the counter hits zero.", "Add the two missing instructions: the sum += element, and the pointer advance by 4 bytes.", "Run: arrays of five, one, zero and eight numbers (with negatives) are tested."],
 learn="Word addresses move in steps of 4 bytes. A loop is a label, a body and a branch back; the exit test decides what happens for an empty array.",
 html=TIPS, design=SUM_BAD, sol=SUM_SOL, tb=asm_tb(SUM_TESTS, 500),
 quiz=[dict(q="An array of 32-bit words starts at address A. Where is element 3?", options=["A + 3", "A + 12", "A + 4", "A + 24"], answer=1, explain="Each word is 4 bytes, so element i is at A + 4*i."),
       dict(q="Which instruction adds a constant to a register?", options=["ADDI", "ADD", "LUI", "SLLI"], answer=0, explain="ADDI rd, rs1, imm: rd = rs1 + imm, with a 12-bit signed immediate.")]),

dict(id="rv-asm-gcd", title="Assembly: a function and the stack",
 problem="The main program calls gcd(a, b) with JAL and expects the answer in a0. The gcd function is written, but it uses s0, a saved register, without saving it. After the call the caller finds its own s0 destroyed.",
 tasks=["Read the calling convention in the comments: s0 is callee-saved, so gcd must restore it.", "Add the SW that saves s0 on the stack in the prologue and the LW that restores it in the epilogue.", "Run: five gcd calls, each checks the answer, s0 and sp."],
 learn="Arguments go in a0..a7, the result in a0 and the return address in ra. A function may freely change t0..t6 and a0..a7, but must give back s0..s11 and sp exactly as it found them: that is what the stack frame is for.",
 html=TIPS, design=GCD_BAD, sol=GCD_SOL, tb=asm_tb(GCD_TESTS, 700),
 quiz=[dict(q="Which register holds the return address after JAL ra, func?", options=["sp", "a0", "ra (x1)", "s0"], answer=2, explain="jal stores the address of the next instruction in the register you name (ra by convention)."),
       dict(q="Who must preserve s0..s11 across a function call?", options=["The caller", "The callee", "The hardware", "Nobody"], answer=1, explain="They are callee-saved: a function that uses them must save and restore them.")]),

dict(id="rv-asm-sort", title="Assembly: bubble sort",
 problem="A bubble sort over n words at 0x300 (signed). The loop structure, the compare and the pass logic are done. The swap is missing, so the array never changes.",
 tasks=["Read the inner loop: a2 = a[i-1], a3 = a[i], skip when already in order.", "Write the swap: two SW instructions, then set the swapped flag t0 = 1.", "Run: mixed, sorted, reversed and negative arrays are tested."],
 learn="Compare-and-swap with a flag is the simplest sort. The same load/compare/store pattern shows up in every memory-copy or search loop; the flag decides when the outer loop ends.",
 html=TIPS, design=SORT_BAD, sol=SORT_SOL, tb=asm_tb(SORT_TESTS, 2500),
 quiz=[dict(q="Which branch is right for a signed compare 'a3 >= a2'?", options=["BGE", "BGEU", "BEQ", "BNE"], answer=0, explain="BGE is the signed greater-or-equal; BGEU treats the operands as unsigned."),
       dict(q="Why is the swapped flag needed?", options=["To end the sort as soon as a full pass changed nothing", "To count comparisons", "To avoid loading twice", "Because SW needs it"], answer=0, explain="If a pass makes no swap, the array is sorted.")]),
]


# ================= more assembly labs (Harris lab 10 and 11 topics, our own programs) =================
B2L_SOL = HEAD + """  task code; begin
    LW   (a0, zero, 12'h200);       // a0 = a big-endian word
    ANDI (t0, a0, 12'hFF);          // byte 0 ...
    SLLI (t0, t0, 24);              // ... goes to byte 3
    SRLI (t1, a0, 8);
    ANDI (t1, t1, 12'hFF);          // byte 1 ...
    SLLI (t1, t1, 16);              // ... goes to byte 2
    SRLI (t2, a0, 16);
    ANDI (t2, t2, 12'hFF);          // byte 2 ...
    SLLI (t2, t2, 8);               // ... goes to byte 1
    SRLI (t3, a0, 24);              // byte 3 goes to byte 0
    OR   (a1, t0, t1);
    OR   (a1, a1, t2);
    OR   (a1, a1, t3);
    SW   (a1, zero, 12'h204);       // byte-swapped word
    HALT;
  end endtask
""" + ASMLIB
B2L_BAD = once(B2L_SOL, """    SRLI (t1, a0, 8);
    ANDI (t1, t1, 12'hFF);          // byte 1 ...
    SLLI (t1, t1, 16);              // ... goes to byte 2
    SRLI (t2, a0, 16);
    ANDI (t2, t2, 12'hFF);          // byte 2 ...
    SLLI (t2, t2, 8);               // ... goes to byte 1
""", """    // TODO: do the same for byte 1 (shift right 8, mask, shift left 16) in t1
    //       and for byte 2 (shift right 16, mask, shift left 8) in t2
    ADDI (t1, zero, 0);
    ADDI (t2, zero, 0);
""")
def _bs(v): return int.from_bytes(v.to_bytes(4, 'big'), 'little')
B2L_TESTS = [("swap 0x%08x" % v, {0x200: v}, {0x204: _bs(v)}) for v in (0x12345678, 0xAABBCCDD, 0x000000FF, 0x80000001, 0xDEADBEEF, 0)]

DF_SOL = HEAD + """  integer L_div9, L_loop, L_done;
  task code; begin
    // ---- main: call div9(x) where x is at 0x200, store the answer at 0x204
    LW   (a0, zero, 12'h200);       // argument goes in a0
    JAL  (ra, L_div9);              // call: ra = address of the next instruction
    SW   (a0, zero, 12'h204);       // the function returns its answer in a0
    SW   (ra, zero, 12'h208);       // ra still holds the return address
    HALT;
    // ---- int div9(unsigned x): 1 if x is divisible by 9, else 0
    L_div9 = n;
    ADDI (t0, zero, 9);
    L_loop = n;
    BLT  (a0, t0, L_done);
    SUB  (a0, a0, t0);
    JAL  (zero, L_loop);
    L_done = n;
    SLTIU(a0, a0, 1);
    JALR (zero, ra, 0);             // return
  end endtask
""" + ASMLIB
DF_BAD = once(DF_SOL, "    JAL  (ra, L_div9);              // call: ra = address of the next instruction\n", "    // TODO: call the function with JAL, keeping the return address in ra\n")
DF_TESTS = []
for v in (27, 28, 0, 81, 5, 72):
    DF_TESTS.append(("div9(%d)" % v, {0x200: v}, {0x204: int(v % 9 == 0)}))

SF_SOL = HEAD + """  integer L_sort, L_outer, L_inner, L_noswap, L_endinner;
  task code; begin
    // ---- main: sort(base = 0x300, n = 0x200) and check that s0 is untouched
    ADDI (s0, zero, 12'h77);
    ADDI (sp, zero, 12'h3F0);
    ADDI (a0, zero, 12'h300);       // argument 1: pointer to the array
    LW   (a1, zero, 12'h200);       // argument 2: number of elements
    JAL  (ra, L_sort);
    SW   (s0, zero, 12'h204);       // s0 must still be 0x77
    SW   (sp, zero, 12'h208);       // sp must be 0x3F0 again
    HALT;
    // ---- void sort(int *a /*a0*/, int n /*a1*/): bubble sort; uses s0 as the swapped flag
    L_sort = n;
    ADDI (sp, sp, -16);
    SW   (s0, sp, 12);              // save s0 because we use it
    L_outer = n;
    ADDI (s0, zero, 0);             // swapped = 0
    ADDI (t1, zero, 1);             // i = 1
    L_inner = n;
    BGE  (t1, a1, L_endinner);
    SLLI (t2, t1, 2);
    ADD  (t2, t2, a0);
    LW   (a2, t2, -4);
    LW   (a3, t2, 0);
    BGE  (a3, a2, L_noswap);
    SW   (a3, t2, -4);
    SW   (a2, t2, 0);
    ADDI (s0, zero, 1);
    L_noswap = n;
    ADDI (t1, t1, 1);
    JAL  (zero, L_inner);
    L_endinner = n;
    BNE  (s0, zero, L_outer);
    LW   (s0, sp, 12);              // restore s0
    ADDI (sp, sp, 16);
    JALR (zero, ra, 0);
  end endtask
""" + ASMLIB
SF_BAD = once(SF_SOL, """    ADDI (a0, zero, 12'h300);       // argument 1: pointer to the array
    LW   (a1, zero, 12'h200);       // argument 2: number of elements
""", """    // TODO: put the arguments in the argument registers:
    //       a0 = the array address 0x300, a1 = the number of elements (word at 0x200)
""")
SF_TESTS = []
for name, arr in (("5 numbers", [9, -2, 4, 4, 0]), ("sorted", [1, 2, 3, 4]), ("reverse", [8, 7, 6, 5, 4, 3])):
    init = {0x200: len(arr)}
    for i, v in enumerate(arr): init[0x300 + 4 * i] = v & M32
    exp = {0x300 + 4 * i: v & M32 for i, v in enumerate(sorted(arr))}; exp[0x204] = 0x77; exp[0x208] = 0x3F0
    SF_TESTS.append(("sort " + name, init, exp))

FACT_SOL = HEAD + """  integer L_fact, L_base, L_mul, L_muldone, L_ep;
  task code; begin
    // ---- main
    LW   (a0, zero, 12'h200);
    ADDI (sp, zero, 12'h3F0);
    JAL  (ra, L_fact);
    SW   (a0, zero, 12'h204);       // n!
    SW   (sp, zero, 12'h208);       // sp must be back at 0x3F0
    HALT;
    // ---- unsigned fact(unsigned n): n < 2 ? 1 : n * fact(n - 1)    (no multiply instruction: add in a loop)
    L_fact = n;
    ADDI (sp, sp, -8);
    SW   (ra, sp, 4);               // save the return address: we call ourselves
    SW   (a0, sp, 0);               // save n: the recursive call changes a0
    ADDI (t0, zero, 2);
    BLT  (a0, t0, L_base);          // n < 2: result is 1
    ADDI (a0, a0, -1);
    JAL  (ra, L_fact);              // a0 = fact(n - 1)
    LW   (t1, sp, 0);               // t1 = n
    ADDI (t2, zero, 0);             // t2 = 0
    L_mul = n;
    BEQ  (t1, zero, L_muldone);
    ADD  (t2, t2, a0);              // t2 += fact(n-1), n times
    ADDI (t1, t1, -1);
    JAL  (zero, L_mul);
    L_muldone = n;
    ADDI (a0, t2, 0);
    JAL  (zero, L_ep);
    L_base = n;
    ADDI (a0, zero, 1);
    L_ep = n;
    LW   (ra, sp, 4);               // restore ra and free the frame
    ADDI (sp, sp, 8);
    JALR (zero, ra, 0);
  end endtask
""" + ASMLIB
FACT_BAD = once(FACT_SOL, "    SW   (a0, sp, 0);               // save n: the recursive call changes a0\n", "    // TODO: save n on the stack too (SW a0 at sp + 0)\n")
FACT_TESTS = [("fact(%d)" % v, {0x200: v}, {0x204: __import__('math').factorial(v), 0x208: 0x3F0}) for v in (0, 1, 2, 3, 5, 6, 7)]

LABS += [
dict(id="rv-asm-big2little", title="Assembly: swap the bytes of a word",
 problem="Convert a 32-bit word from big-endian to little-endian: read it from 0x200, reverse its four bytes and store the result at 0x204. Byte 0 is done; bytes 1 and 2 are missing.",
 tasks=["See how byte 0 is moved: mask with ANDI, move with SLLI.", "Do bytes 1 and 2 the same way: shift right to bring the byte down, mask it, shift left to its new place.", "Run: six values are swapped and compared."],
 learn="Shifts and masks are the RISC-V way to take a word apart. Endianness only matters when bytes cross a boundary, as in network protocols or files.",
 html=TIPS, design=B2L_BAD, sol=B2L_SOL, tb=asm_tb(B2L_TESTS, 300),
 quiz=[dict(q="Which instruction keeps only the low byte of a register?", options=["ANDI rd, rs, 0xFF", "ORI rd, rs, 0xFF", "SLLI rd, rs, 8", "SRLI rd, rs, 24"], answer=0, explain="AND with 0xFF clears everything except bits 7:0."),
       dict(q="RISC-V memory is little-endian. Where is the least significant byte of a word?", options=["At the lowest address", "At the highest address", "In the middle", "It depends on the register"], answer=0, explain="Little-endian stores the least significant byte first, at the lowest address.")]),

dict(id="rv-asm-div9fn", title="Assembly: write the function call",
 problem="Turn the divisible-by-9 loop into a function. The function itself is done: argument in a0, result in a0, return with jalr. The call in main is missing.",
 tasks=["Put the argument in a0 (it is already loaded).", "Call the function with JAL ra, label.", "Run: the answer must come back in a0 and ra must still hold the return address afterwards."],
 learn="A call is just a jump that remembers where to come back: JAL writes PC+4 into ra, and JALR x0, ra, 0 jumps back. Arguments and results travel in a0 to a7.",
 html=TIPS, design=DF_BAD, sol=DF_SOL, tb=asm_tb(DF_TESTS, 400),
 quiz=[dict(q="Which register holds the return address by convention?", options=["ra (x1)", "sp (x2)", "a0 (x10)", "t0 (x5)"], answer=0, explain="ra is x1: jal ra, f links there and ret jumps back through it."),
       dict(q="Where does a function put its return value?", options=["a0", "ra", "sp", "x0"], answer=0, explain="a0 (and a1 for 64-bit results) is the return-value register.")]),

dict(id="rv-asm-sortfn", title="Assembly: pass arguments to a sort function",
 problem="The bubble sort is now a function sort(a0 = array address, a1 = count). It saves and restores s0, which it uses. The caller forgot to set up the arguments.",
 tasks=["Load a0 with the address 0x300 (ADDI from zero).", "Load a1 with the element count from 0x200.", "Run: arrays are sorted, s0 is still 0x77 and sp is back to 0x3F0 afterwards."],
 learn="The convention is a contract: the caller sets a0..a7, the callee keeps s0..s11 and sp. When both follow it, any function can call any other.",
 html=TIPS, design=SF_BAD, sol=SF_SOL, tb=asm_tb(SF_TESTS, 1500),
 quiz=[dict(q="Which registers can a function overwrite freely?", options=["t0 to t6 and a0 to a7", "s0 to s11", "sp", "ra only"], answer=0, explain="Temporaries and argument registers are caller-saved: the caller expects them to change."),
       dict(q="Why does sort save s0 on the stack?", options=["It uses s0 and s0 is callee-saved", "To pass an argument", "Because the stack is faster", "To hold the return address"], answer=0, explain="A callee that uses s0 must restore it before returning.")]),

dict(id="rv-asm-fact", title="Assembly: recursive factorial",
 problem="fact(n) = n * fact(n - 1) with fact(0) = fact(1) = 1, written as a recursive function with a stack frame. RV32I has no multiply, so the product is an addition loop. The function forgets to save n before it calls itself.",
 tasks=["Read the prologue: ra is saved because the function calls itself.", "Add the missing SW that saves n (a0) at sp + 0.", "Run: 0! to 7! are checked and sp must come back to 0x3F0."],
 learn="Recursion needs a stack frame per call: the return address and everything you still need after the call. Without saving n, the recursive call destroys it.",
 html=TIPS, design=FACT_BAD, sol=FACT_SOL, tb=asm_tb(FACT_TESTS, 2500),
 quiz=[dict(q="What happens if a recursive function does not save ra?", options=["It returns to the wrong place after the inner call", "Nothing", "The stack grows", "n changes"], answer=0, explain="The inner jal overwrites ra, so the outer return would loop back inside the function."),
       dict(q="How deep does fact(5) recurse?", options=["5 calls below the first", "1 call", "25 calls", "No recursion"], answer=0, explain="fact(5) calls fact(4) ... fact(1): five stack frames in total.")]),
]
