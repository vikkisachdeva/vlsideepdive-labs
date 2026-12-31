"""Testbench generators for the RISC-V labs. Expected values come from the reference ISS in rvlib.py."""
from rvlib import assemble, run, hexw

DATA = 0x200            # data region (word index 128): programs store their results here

BASIC = """
        addi x1, x0, 0x200      # x1 = base of the result area
        addi x2, x0, 7
        addi x3, x0, 5
        add  x4, x2, x3         # 12
        sub  x5, x2, x3         # 2
        and  x6, x2, x3         # 5
        or   x7, x2, x3         # 7
        slt  x8, x3, x2         # 1
        sw   x4, 0(x1)
        sw   x5, 4(x1)
        sw   x6, 8(x1)
        sw   x7, 12(x1)
        sw   x8, 16(x1)
        lw   x9, 0(x1)          # reload 12
        add  x9, x9, x9         # 24
        sw   x9, 20(x1)
        addi x10, x0, 0         # i
        addi x11, x0, 0         # sum
        addi x12, x0, 5
loop:   addi x10, x10, 1
        add  x11, x11, x10
        beq  x10, x12, out
        jal  x0, loop
out:    sw   x11, 24(x1)        # 1+2+3+4+5 = 15
        jal  x13, skip          # x13 = address of the next instruction
        addi x14, x0, 1         # skipped
skip:   sw   x13, 28(x1)
        xor  x15, x2, x3        # 2
        slli x16, x2, 4         # 112
        sw   x15, 32(x1)
        sw   x16, 36(x1)
        addi x17, x0, -9
        srai x18, x17, 1        # -5
        srli x19, x17, 28       # 15
        sw   x18, 40(x1)
        sw   x19, 44(x1)
        sltu x20, x3, x17       # 5 < 0xFFFFFFF7 -> 1
        sw   x20, 48(x1)
done:   jal  x0, done
"""
BASIC_LABELS = ['x2+x3 (add)', 'x2-x3 (sub)', 'x2&x3 (and)', 'x2|x3 (or)', 'slt x3<x2', 'lw then add', 'loop sum 1..5 (beq/jal)',
                'jal link address', 'xor', 'slli', 'srai of a negative number', 'srli', 'sltu (unsigned compare)']

FULL = """
        addi x1, x0, 0x200
        lui  x2, 0x12345        # 0x12345000
        addi x2, x2, 0x678      # 0x12345678
        sw   x2, 0(x1)
        auipc x3, 1             # pc + 0x1000
        sw   x3, 4(x1)
        addi x4, x0, -5
        addi x5, x0, 3
        blt  x4, x5, l1         # signed: taken
        addi x6, x0, 99
l1:     bltu x4, x5, l2         # unsigned: -5 is huge, not taken
        addi x7, x0, 21
l2:     bge  x5, x4, l3         # signed: taken
        addi x7, x0, 99
l3:     bgeu x5, x4, l4         # unsigned: not taken
        addi x8, x0, 34
l4:     bne  x4, x5, l5         # taken
        addi x8, x0, 99
l5:     sw   x6, 8(x1)          # 0
        sw   x7, 12(x1)         # 21
        sw   x8, 16(x1)         # 34
        jal  x9, fn             # call
        sw   x10, 20(x1)        # result of the function
        j    done
fn:     addi x10, x5, 100       # 103
        jalr x0, x9, 0          # return
done:   sw   x5, 24(x1)
fin:    j    fin
"""
FULL_LABELS = ['lui+addi builds 0x12345678', 'auipc', 'blt not skipped wrongly (x6)', 'bltu / x7', 'bgeu / x8', 'jal + jalr call/return', 'after return']

HAZ = """
        addi x1, x0, 0x200
        addi x2, x0, 3
        add  x3, x2, x2         # 6    needs x2 from the instruction just before (forward from MEM)
        add  x4, x3, x2         # 9    needs x3 (MEM) and x2 (WB)
        add  x5, x4, x3         # 15   needs x4 (MEM) and x3 (WB)
        sw   x5, 0(x1)
        lw   x6, 0(x1)          # 15
        add  x7, x6, x2         # 18   load-use hazard: needs one stall
        sw   x7, 4(x1)
        addi x8, x0, 4
        addi x9, x0, 0
l1:     addi x9, x9, 10
        addi x8, x8, -1
        bne  x8, x0, l1         # taken 3 times: wrong-path instructions must be flushed
        sw   x9, 8(x1)          # 40
        lw   x10, 8(x1)
        beq  x10, x9, t1        # load-use feeding a branch
        addi x11, x0, 111       # must NOT execute
t1:     sw   x11, 12(x1)        # 0
        jal  x12, f1
        addi x13, x0, 77        # must NOT execute
f1:     add  x14, x12, x0       # uses the link register of the jal just before
        sw   x14, 16(x1)
        sub  x15, x7, x5        # 3
        slli x16, x15, 4        # 48
        sw   x16, 20(x1)
        lw   x17, 20(x1)
        sw   x17, 24(x1)        # load then store of the loaded value
fin:    j    fin
"""
HAZ_LABELS = ['forward MEM/WB chain', 'load-use stall', 'loop with taken branches (flush)', 'branch after load', 'flush of wrong-path instruction', 'jal link used by next instruction', 'shift after sub', 'load then store']


def expected(asm, nwords, base=DATA):
    words = assemble(asm)
    x, mem, steps, tr = run(words)
    return words, [mem[base // 4 + i] for i in range(nwords)], steps, x, tr


def mem_init(words, ind='    '):
    return '\n'.join('%simem[%d] = %s;' % (ind, i, hexw(w)) for i, w in enumerate(words))


def check_block(labels, exp_words, base=DATA, mem='dmem', n=None):
    n = len(exp_words)
    lines = ['    exp[%d] = %s;' % (i, hexw(w)) for i, w in enumerate(exp_words)]
    lab = ['    lab[%d] = "%s";' % (i, labels[i] if i < len(labels) else 'word %d' % i) for i in range(n)]
    return '\n'.join(lines), '\n'.join(lab)


def core_tb(kind, asm, labels, cycles, top='rv_sc', extra_decl='', extra_check=''):
    """kind: sc | pipe | mc.  Checks the result words the program leaves at 0x200.."""
    words, exp, steps, x, tr = expected(asm, len(labels))
    nexp = len(exp)
    e, l = check_block(labels, exp)
    if kind == 'sc':
        mems = """  reg [31:0] imem [0:255]; reg [31:0] dmem [0:255];
  wire [31:0] pc, instr, aluout, writedata, readdata; wire memwrite;
  assign instr = imem[pc[9:2]];
  assign readdata = dmem[aluout[9:2]];
  always @(posedge clk) if (memwrite) dmem[aluout[9:2]] <= writedata;
  %s dut (.clk(clk), .reset(reset), .pc(pc), .instr(instr), .memwrite(memwrite), .aluout(aluout), .writedata(writedata), .readdata(readdata));""" % top
        mread = 'dmem'
    elif kind == 'pipe':
        mems = """  reg [31:0] imem [0:255]; reg [31:0] dmem [0:255];
  wire [31:0] pcf, instrf, aluoutm, writedatam, readdatam; wire memwritem;
  assign instrf = imem[pcf[9:2]];
  assign readdatam = dmem[aluoutm[9:2]];
  always @(posedge clk) if (memwritem) dmem[aluoutm[9:2]] <= writedatam;
  %s dut (.clk(clk), .reset(reset), .pcf(pcf), .instrf(instrf), .memwritem(memwritem), .aluoutm(aluoutm), .writedatam(writedatam), .readdatam(readdatam));""" % top
        mread = 'dmem'
    else:
        mems = """  reg [31:0] imem [0:255]; reg [31:0] dmem [0:255];   // imem is the unified memory; dmem unused
  wire [31:0] adr, writedata, readdata; wire memwrite;
  assign readdata = imem[adr[9:2]];
  always @(posedge clk) if (memwrite) imem[adr[9:2]] <= writedata;
  %s dut (.clk(clk), .reset(reset), .adr(adr), .writedata(writedata), .memwrite(memwrite), .readdata(readdata));""" % top
        mread = 'imem'
    return f"""module tb;
  reg clk = 0, reset = 1;
{mems}
  reg [31:0] exp [0:{nexp - 1}]; reg [8*34-1:0] lab [0:{nexp - 1}];
  integer i, errors;
  always #5 clk = ~clk;
{extra_decl}
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    for (i = 0; i < 256; i = i + 1) begin imem[i] = 32'h00000013; dmem[i] = 32'b0; end
{mem_init(words)}
{e}
{l}
    #22 reset = 0;
    repeat ({cycles}) @(posedge clk);
    #1 errors = 0;
    for (i = 0; i < {nexp}; i = i + 1) begin
      if ({mread}[128 + i] === exp[i]) $display("mem[0x%03h] = 0x%08h  ok      %0s", 32'h200 + 4*i, {mread}[128 + i], lab[i]);
      else begin
        $display("mem[0x%03h] = 0x%08h  WRONG, expected 0x%08h   <-- %0s", 32'h200 + 4*i, {mread}[128 + i], exp[i], lab[i]);
        errors = errors + 1;
      end
    end
{extra_check}
    if (errors == 0) $display("PASS: the program left every result in memory as the reference model says");
    else $display("FAIL: %0d of {nexp} results are wrong", errors);
    $finish;
  end
endmodule
"""
