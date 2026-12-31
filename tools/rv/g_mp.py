import random
from rvlib import *
import cores as C
from g_isa import once
import tbgen as T

G = ("rv-mp", "Multicycle and pipelined processors")

MC_MODS = lambda ctrl=None, top=None: '\n'.join([C.IMM, C.ALU, C.RF, C.ALUDEC, ctrl or C.MC_CTRL, top or C.MC_TOP])
PIPE_MODS = lambda fwd=None, haz=None, top=None: '\n'.join([C.IMM, C.ALU, C.BRCMP, C.MAINDEC, C.ALUDEC, fwd or C.FWD, haz or C.HAZCTL, C.PIPE_HAZ, top or C.PIPE_TOP])

# ------------------------------------------------------------------ multicycle FSM
CT_BAD = C.MC_CTRL
CT_BAD = once(CT_BAD, "MEMADR:   nextstate = (op == 7'b0000011) ? MEMREAD : MEMWRITE;", "MEMADR:   nextstate = (op == 7'b0000011) ? MEMWRITE : MEMREAD;")
CT_BAD = once(CT_BAD, "ALUWB:    begin resultsrc = 2'd0; regwrite = 1; end", "ALUWB:    begin resultsrc = 2'd0; end")
CT_BAD = once(CT_BAD, "aluop = 2'd1; resultsrc = 2'd0; branch = 1; end", "aluop = 2'd1; resultsrc = 2'd0; branch = 0; end")
CT_BAD = CT_BAD.replace("// Multicycle controller", "// TODO: three states are wrong. The state diagram is in the brief above.\n// Multicycle controller", 1)

# outputs: alusrca alusrcb resultsrc adrsrc irwrite pcwrite regwrite memwrite alucontrol
ST = {  # name: (alusrca, alusrcb, resultsrc, adrsrc, irwrite, pcupdate, regwrite, memwrite, aluop, branch)
 'FETCH': (0, 2, 2, 0, 1, 1, 0, 0, 0, 0), 'DECODE': (1, 1, 0, 0, 0, 0, 0, 0, 0, 0), 'MEMADR': (2, 1, 0, 0, 0, 0, 0, 0, 0, 0),
 'MEMREAD': (0, 0, 0, 1, 0, 0, 0, 0, 0, 0), 'MEMWB': (0, 0, 1, 0, 0, 0, 1, 0, 0, 0), 'MEMWRITE': (0, 0, 0, 1, 0, 0, 0, 1, 0, 0),
 'EXECUTER': (2, 0, 0, 0, 0, 0, 0, 0, 2, 0), 'EXECUTEI': (2, 1, 0, 0, 0, 0, 0, 0, 2, 0), 'ALUWB': (0, 0, 0, 0, 0, 0, 1, 0, 0, 0),
 'BEQ': (2, 0, 0, 0, 0, 0, 0, 0, 1, 1), 'JAL': (1, 2, 0, 0, 0, 1, 0, 0, 0, 0)}
FLOW = {'lw': ['FETCH', 'DECODE', 'MEMADR', 'MEMREAD', 'MEMWB'], 'sw': ['FETCH', 'DECODE', 'MEMADR', 'MEMWRITE'],
        'R': ['FETCH', 'DECODE', 'EXECUTER', 'ALUWB'], 'I': ['FETCH', 'DECODE', 'EXECUTEI', 'ALUWB'],
        'beq': ['FETCH', 'DECODE', 'BEQ'], 'jal': ['FETCH', 'DECODE', 'JAL', 'ALUWB']}


def alu_ctl(aluop, opb5, f3, f7):
    if aluop == 0: return 0
    if aluop == 1: return 1
    if f3 == 0: return 1 if (opb5 and f7) else 0
    if f3 == 5: return 9 if f7 else 8
    return {1: 7, 2: 5, 3: 6, 4: 4, 6: 3, 7: 2}[f3]


def fsm_tb():
    cases = [("lw", 0b0000011, 0, 0, 0, 'lw'), ("sw", 0b0100011, 2, 0, 0, 'sw'), ("add", 0b0110011, 0, 0, 0, 'R'), ("sub", 0b0110011, 0, 1, 0, 'R'),
             ("sra", 0b0110011, 5, 1, 0, 'R'), ("slt", 0b0110011, 2, 0, 0, 'R'), ("addi", 0b0010011, 0, 0, 0, 'I'), ("xori", 0b0010011, 4, 0, 0, 'I'),
             ("beq (not equal)", 0b1100011, 0, 0, 0, 'beq'), ("beq (equal)", 0b1100011, 0, 0, 1, 'beq'), ("jal", 0b1101111, 0, 0, 0, 'jal'),
             ("lw again", 0b0000011, 2, 0, 0, 'lw')]
    body = []
    for name, op, f3, f7, zero, fl in cases:
        body.append("    // ---- " + name)
        body.append("    op = 7'b%s; funct3 = 3'd%d; funct7b5 = 1'b%d; zero = 1'b%d;" % (format(op, '07b'), f3, f7, zero))
        for st in FLOW[fl]:
            a, b, r, adr, ir, pu, rw, mw, aop, br = ST[st]
            pcw = (br & zero) | pu
            ctl = alu_ctl(aop, (op >> 5) & 1, f3, f7)
            body.append("    check(15'b%s, \"%s %s\");" % (format(a, '02b') + format(b, '02b') + format(r, '02b') + str(adr) + str(ir) + str(pcw) + str(rw) + str(mw) + format(ctl, '04b'), name, st))
    return f"""module tb;
  reg clk = 0, reset = 1; reg [6:0] op = 0; reg [2:0] funct3 = 0; reg funct7b5 = 0, zero = 0;
  wire [2:0] immsrc; wire [1:0] alusrca, alusrcb, resultsrc; wire adrsrc, irwrite, pcwrite, regwrite, memwrite; wire [3:0] alucontrol;
  rv_mc_ctrl dut (clk, reset, op, funct3, funct7b5, zero, immsrc, alusrca, alusrcb, resultsrc, adrsrc, alucontrol, irwrite, pcwrite, regwrite, memwrite);
  always #5 clk = ~clk;
  integer errors = 0, checks = 0;
  wire [14:0] outs = {{alusrca, alusrcb, resultsrc, adrsrc, irwrite, pcwrite, regwrite, memwrite, alucontrol}};
  task check(input [14:0] e, input [8*30-1:0] what); begin
    #1; checks = checks + 1;
    if (outs === e) $display("%0s ok", what);
    else begin errors = errors + 1;
      $display("%0s  <-- alusrca alusrcb resultsrc adrsrc irwrite pcwrite regwrite memwrite alucontrol = %b %b %b %b %b %b %b %b %0d, expected %b %b %b %b %b %b %b %b %0d",
               what, alusrca, alusrcb, resultsrc, adrsrc, irwrite, pcwrite, regwrite, memwrite, alucontrol,
               e[14:13], e[12:11], e[10:9], e[8], e[7], e[6], e[5], e[4], e[3:0]);
    end
    @(negedge clk);
  end endtask
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    repeat (2) @(posedge clk); @(negedge clk); reset = 0;       // the FSM is now in FETCH
{chr(10).join(body)}
    if (errors == 0) $display("PASS: every state of every instruction drives the right control signals (%0d checks)", checks);
    else $display("FAIL: %0d of %0d cycles are wrong", errors, checks);
    $finish;
  end
endmodule
"""


STATES = """<table class="mm"><tr><th>State</th><th>What happens</th><th>Next</th></tr>
<tr><td>FETCH</td><td>IR = mem[PC]; PC = PC + 4</td><td>DECODE</td></tr>
<tr><td>DECODE</td><td>read registers; ALUOut = OldPC + imm (branch target)</td><td>by opcode</td></tr>
<tr><td>MEMADR</td><td>ALUOut = rs1 + imm</td><td>MEMREAD (lw) or MEMWRITE (sw)</td></tr>
<tr><td>MEMREAD / MEMWB</td><td>Data = mem[ALUOut]; rd = Data</td><td>MEMWB, FETCH</td></tr>
<tr><td>MEMWRITE</td><td>mem[ALUOut] = rs2</td><td>FETCH</td></tr>
<tr><td>EXECUTER / EXECUTEI</td><td>ALUOut = rs1 op rs2 / imm</td><td>ALUWB</td></tr>
<tr><td>ALUWB</td><td>rd = ALUOut</td><td>FETCH</td></tr>
<tr><td>BEQ</td><td>compare; if equal PC = ALUOut (branch target)</td><td>FETCH</td></tr>
<tr><td>JAL</td><td>PC = OldPC + imm; ALUOut = PC + 4</td><td>ALUWB</td></tr></table>"""

# ------------------------------------------------------------------ multicycle CPU
MC_BAD = C.MC_TOP
MC_BAD = once(MC_BAD, "(alusrcb == 2'd1) ? imm   : 32'd4;", "(alusrcb == 2'd1) ? imm   : 32'd0;")
MC_BAD = once(MC_BAD, "assign writedata = b;", "assign writedata = a;")
MC_BAD = once(MC_BAD, "if (irwrite) begin oldpc <= pc; instr <= readdata; end", "oldpc <= pc; if (irwrite) instr <= readdata;")
MC_BAD = MC_BAD.replace("// Multicycle RV32I", "// TODO: the datapath has three bugs: the PC increment, the store data and OldPC.\n// Multicycle RV32I", 1)

# ------------------------------------------------------------------ forwarding
FW_BAD = C.FWD
FW_BAD = once(FW_BAD, """    if (rs1e != 5'd0 && rs1e == rdm && regwritem)      forwarda = 2'b10;   // MEM holds the newest value
    else if (rs1e != 5'd0 && rs1e == rdw && regwritew) forwarda = 2'b01;""", """    if (rs1e != 5'd0 && rs1e == rdw && regwritew)      forwarda = 2'b01;
    else if (rs1e != 5'd0 && rs1e == rdm && regwritem) forwarda = 2'b10;""")
FW_BAD = once(FW_BAD, "if (rs2e != 5'd0 && rs2e == rdm && regwritem)      forwardb = 2'b10;", "if (rs2e == rdm && regwritem)      forwardb = 2'b10;")
FW_BAD = once(FW_BAD, "else if (rs2e != 5'd0 && rs2e == rdw && regwritew) forwardb = 2'b01;", "else if (rs2e == rdw)      forwardb = 2'b01;")
FW_BAD = FW_BAD.replace("// Forwarding unit", "// TODO: three mistakes. (1) when MEM and WB both match, MEM is newer; (2) x0 never forwards; (3) regwrite must be checked.\n// Forwarding unit", 1)


def fwd_tb():
    rnd = random.Random(3)
    def model(rs1e, rs2e, rdm, rdw, rwm, rww):
        def one(r):
            if r != 0 and r == rdm and rwm: return 2
            if r != 0 and r == rdw and rww: return 1
            return 0
        return one(rs1e), one(rs2e)
    cases = [(1, 2, 1, 1, 1, 1), (1, 2, 1, 1, 0, 1), (1, 2, 3, 1, 1, 1), (0, 0, 0, 0, 1, 1), (4, 5, 5, 4, 1, 1), (4, 5, 6, 7, 1, 1), (9, 9, 9, 9, 0, 0), (2, 3, 2, 3, 1, 0), (7, 7, 1, 7, 0, 1), (6, 8, 0, 0, 1, 1)]
    for _ in range(40):
        cases.append((rnd.randrange(4), rnd.randrange(4), rnd.randrange(4), rnd.randrange(4), rnd.randrange(2), rnd.randrange(2)))
    n = len(cases)
    v = '\n'.join("    A[%d] = {5'd%d,5'd%d,5'd%d,5'd%d,1'b%d,1'b%d, 2'd%d,2'd%d};" % ((i,) + c + model(*c)) for i, c in enumerate(cases))
    return f"""module tb;
  reg [4:0] rs1e, rs2e, rdm, rdw; reg regwritem, regwritew; wire [1:0] forwarda, forwardb;
  reg [33:0] A [0:{n - 1}]; reg [1:0] ea, eb; integer i, errors = 0;
  rv_fwd dut (rs1e, rs2e, rdm, rdw, regwritem, regwritew, forwarda, forwardb);
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
{v}
    for (i = 0; i < {n}; i = i + 1) begin
      {{rs1e, rs2e, rdm, rdw, regwritem, regwritew, ea, eb}} = A[i]; #2;
      if ({{forwarda, forwardb}} !== {{ea, eb}}) begin errors = errors + 1;
        if (errors <= 8) $display("rs1e=%0d rs2e=%0d rdm=%0d rdw=%0d regwritem=%b regwritew=%b  forwarda/b = %0d/%0d  <-- expected %0d/%0d", rs1e, rs2e, rdm, rdw, regwritem, regwritew, forwarda, forwardb, ea, eb); end
    end
    if (errors == 0) $display("PASS: the forwarding unit is right in all {n} situations");
    else $display("FAIL: %0d of {n} situations are wrong", errors);
    $finish;
  end
endmodule
"""


# ------------------------------------------------------------------ hazard control
HZ_BAD = C.HAZCTL
HZ_BAD = once(HZ_BAD, "wire lwstall = loadE && rde != 5'd0 && (rde == rs1d || rde == rs2d);", "wire lwstall = loadE && (rde == rs1d || rde == rs2d);")
HZ_BAD = once(HZ_BAD, "assign flushd = pcsrce;", "assign flushd = 1'b0;")
HZ_BAD = once(HZ_BAD, "assign flushe = lwstall | pcsrce;", "assign flushe = pcsrce;")
HZ_BAD = HZ_BAD.replace("// Stall / flush control.", "// TODO: three things are missing: the x0 exception, the flush of the decode stage and the bubble for a load-use stall.\n// Stall / flush control.", 1)


def hz_tb():
    rnd = random.Random(5)
    cases = []
    for rs1 in range(0, 3):
        for rs2 in range(0, 3):
            for rde in range(0, 3):
                for ld in (0, 1):
                    for pc in (0, 1):
                        cases.append((rs1, rs2, rde, ld, pc))
    out = []
    for rs1, rs2, rde, ld, pc in cases:
        lw = int(bool(ld) and rde != 0 and (rde == rs1 or rde == rs2))
        out.append((rs1, rs2, rde, ld, pc, lw, lw, pc, lw | pc))
    n = len(out)
    v = '\n'.join("    A[%d] = {5'd%d,5'd%d,5'd%d,1'b%d,1'b%d, 1'b%d,1'b%d,1'b%d,1'b%d};" % ((i,) + o[:5] + (o[5], o[6], o[7], o[8])) for i, o in enumerate(out))
    return f"""module tb;
  reg [4:0] rs1d, rs2d, rde; reg loadE, pcsrce; wire stallf, stalld, flushd, flushe;
  reg [23:0] A [0:{n - 1}]; reg [3:0] e; integer i, errors = 0;
  rv_hazctl dut (rs1d, rs2d, rde, loadE, pcsrce, stallf, stalld, flushd, flushe);
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
{v}
    for (i = 0; i < {n}; i = i + 1) begin
      {{rs1d, rs2d, rde, loadE, pcsrce, e}} = A[i]; #2;
      if ({{stallf, stalld, flushd, flushe}} !== e) begin errors = errors + 1;
        if (errors <= 8) $display("rs1d=%0d rs2d=%0d rde=%0d loadE=%b pcsrce=%b  stallf/stalld/flushd/flushe = %b  <-- expected %b", rs1d, rs2d, rde, loadE, pcsrce, {{stallf, stalld, flushd, flushe}}, e); end
    end
    if (errors == 0) $display("PASS: stall and flush are right in all {n} situations");
    else $display("FAIL: %0d of {n} situations are wrong", errors);
    $finish;
  end
endmodule
"""


# ------------------------------------------------------------------ pipelined CPU
PP_BAD = C.PIPE_TOP
PP_BAD = once(PP_BAD, "assign aluoutm_fwd = (resultsrcm == 2'd2) ? pcplus4m : aluoutm_r;", "assign aluoutm_fwd = aluoutm_r;")
PP_BAD = once(PP_BAD, "always @(negedge clk) if (regwritew && rdw != 5'd0) rfile[rdw] <= resultw;", "always @(posedge clk) if (regwritew && rdw != 5'd0) rfile[rdw] <= resultw;")
PP_BAD = once(PP_BAD, "rv_brcmp bc  (srcae_f, srcbe_f, funct3e, takene);", "rv_brcmp bc  (rd1e, rd2e, funct3e, takene);")
PP_BAD = PP_BAD.replace("// 5-stage pipelined RV32I", "// TODO: three bugs. (1) forwarding the link value of jal, (2) when the register file is written, (3) the branch comparator input.\n// 5-stage pipelined RV32I", 1)

PIPE_PIC = """<pre style="line-height:1.15;font-size:12px">  IF        ID         EX         MEM        WB
+-----+   +------+   +------+   +------+   +------+
| PC  |-->| IF/ID|-->| ID/EX|-->|EX/MEM|-->|MEM/WB|
|imem |   | regs |   | ALU  |   | dmem |   | mux  |
+-----+   +------+   +------+   +------+   +------+
    ^         |  hazard unit: stall / flush     |
    |         +--- forwarding: MEM -> EX, WB -> EX
    +---- branch / jump target from EX (2 bubbles)</pre>"""

LABS = [
dict(id="rv-mc-fsm", title="Multicycle controller: the FSM",
 problem="In the multicycle processor one instruction takes several clock cycles and a finite state machine steps through them. The testbench checks every control output in every state of lw, sw, add, sub, sra, slt, addi, xori, beq and jal. Three states are wrong: after MEMADR the next states are swapped, ALUWB does not write the register file, and BEQ never updates the PC.",
 tasks=["Read the table of states above.", "Fix the three states in rv_mc_ctrl.", "Run: the testbench compares the packed control outputs cycle by cycle and names the instruction and state that disagree."],
 learn="Multicycle reuses one ALU and one memory by spending a cycle on each step. A lw takes 5 cycles, an R-type 4, a branch 3. The control FSM is the only place that knows the schedule.",
 html=STATES, design=MC_MODS(ctrl=CT_BAD), sol=MC_MODS(), tb=fsm_tb(),
 quiz=[dict(q="Why does a multicycle processor need extra registers (IR, Data, A, B, ALUOut)?", options=["To hold values from one cycle to the next", "To make the clock faster", "To store the program", "To avoid using a register file"], answer=0, explain="With one shared memory and ALU, intermediate results must survive between cycles."),
       dict(q="How many cycles does a lw take in this design?", options=["3", "4", "5", "1"], answer=2, explain="FETCH, DECODE, MEMADR, MEMREAD, MEMWB: five cycles.")]),

dict(id="rv-mc-cpu", title="Multicycle processor: the datapath",
 problem="The controller is correct but the multicycle datapath has three bugs: PC + 4 is computed with the wrong constant, a store writes rs1 instead of rs2, and OldPC is overwritten every cycle so branches and jal go to the wrong place.",
 tasks=["Use the waveform of pc and state to see which instruction goes wrong.", "Fix the three lines in rv_mc.", "Run: a test program (arithmetic, loops, loads, stores, a jal) is run with a unified instruction/data memory and every result checked."],
 learn="OldPC is needed because by the time a branch is resolved the PC has already moved to PC + 4. Keeping it only when an instruction is fetched is what makes the branch target right.",
 design=MC_MODS(top=MC_BAD), sol=MC_MODS(), tb=T.core_tb('mc', T.BASIC, T.BASIC_LABELS, 1200, 'rv_mc'),
 quiz=[dict(q="Why does the multicycle design need OldPC?", options=["The PC changes in FETCH but branch targets are relative to the instruction's own address", "To store the return address of jalr", "To hold the immediate", "To count cycles"], answer=0, explain="PC is already PC+4 when the branch target is computed in DECODE, so we need the original value."),
       dict(q="Which data does a store write to memory?", options=["rs1", "rs2", "The immediate", "The ALU result"], answer=1, explain="sw rs2, off(rs1): rs1 + off is the address and rs2 is the data.")]),

dict(id="rv-fwd", title="Pipeline forwarding unit",
 problem="In a 5-stage pipeline an instruction often needs a result that has not been written back yet. The forwarding unit decides, for each ALU input in EX, whether to take the register file value, the value in WB or the value in MEM. This one has three mistakes.",
 tasks=["MEM is newer than WB: if both match rs1e, MEM wins.", "Never forward register x0, and only forward when the older instruction really writes (regwrite = 1).", "Run: 50 directed and random situations are compared with the reference."],
 learn="Forwarding removes most data hazards without stalling: the result is bypassed from where it is produced (end of EX, end of MEM) straight to the ALU input that needs it.",
 html=PIPE_PIC, design=PIPE_MODS(fwd=FW_BAD), sol=PIPE_MODS(), tb=fwd_tb(),
 quiz=[dict(q="add x3, x1, x2 then sub x4, x3, x5. Where does sub get x3?", options=["From the register file", "Forwarded from the MEM stage", "It must stall two cycles", "From the PC"], answer=1, explain="When sub is in EX, add is in MEM with its result already computed."),
       dict(q="Why must forwarding ignore x0?", options=["x0 is always 0 even if an instruction names it as rd", "x0 is too slow", "x0 is the stack pointer", "It is optional"], answer=0, explain="An instruction like addi x0, x1, 5 'writes' x0 but the value must never be used.")]),

dict(id="rv-loaduse", title="Pipeline hazards: load-use stall and flush",
 problem="Some hazards cannot be solved by forwarding: a lw result exists only at the end of MEM, so an instruction that needs it in the next cycle has to wait one cycle (stall). A taken branch or jump discovered in EX has to flush the two wrong-path instructions behind it.",
 tasks=["The stall must not trigger when the load writes x0.", "On a taken branch/jump flush the decode stage as well.", "A stall must insert a bubble into EX (flushe). Run: 108 combinations of registers, loads and branches."],
 learn="A load-use hazard costs one cycle. A taken branch decided in EX costs two. Better compilers schedule an independent instruction after a load; better CPUs predict branches.",
 html=PIPE_PIC, design=PIPE_MODS(haz=HZ_BAD), sol=PIPE_MODS(), tb=hz_tb(),
 quiz=[dict(q="How many cycles is lw x1, 0(x2) followed by add x3, x1, x1 delayed?", options=["0", "1", "2", "3"], answer=1, explain="One stall cycle, then forwarding from WB supplies the loaded value."),
       dict(q="A branch is resolved in EX and taken. How many fetched instructions are flushed?", options=["0", "1", "2", "3"], answer=2, explain="The instructions in IF and ID are on the wrong path.")]),

dict(id="rv-pipe-cpu", title="Pipelined processor: find three bugs",
 problem="The whole 5-stage pipeline with forwarding, stalls and flushes is here, with three bugs hidden in it: jal results are forwarded wrongly, the register file is written at the wrong clock edge, and the branch compares un-forwarded values.",
 tasks=["Run the testbench first: the memory words that are wrong tell you which feature is broken (link register? branch after addi? write-then-read?).", "Fix the three lines marked in the TODO.", "Run again until the test program, with all kinds of hazards, gives the right results."],
 learn="The pipeline is the same logic as the single-cycle processor plus pipeline registers, forwarding and hazard control. Almost every real bug is a hazard case that the test program did not cover.",
 html=PIPE_PIC, design=PIPE_MODS(top=PP_BAD), sol=PIPE_MODS(), tb=T.core_tb('pipe', T.HAZ, T.HAZ_LABELS, 500, 'rv_pipe'),
 quiz=[dict(q="Why does this design write the register file on the falling clock edge?", options=["So a value written in WB can be read in ID in the same cycle", "To save power", "To make the clock slower", "Because x0 needs it"], answer=0, explain="Writing in the first half and reading in the second half removes the WB-to-ID hazard."),
       dict(q="Which hazard does jal create for the next instruction?", options=["It needs the link value PC+4 forwarded, not the ALU result", "None", "A structural hazard", "A branch misprediction"], answer=0, explain="jal's ALU result is the target address, but rd gets PC+4, so forwarding must select that.")]),
]
