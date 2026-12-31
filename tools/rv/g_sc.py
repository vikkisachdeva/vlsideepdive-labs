from rvlib import *
import cores as C
from g_isa import once
import tbgen as T

G = ("rv-sc", "Single-cycle processor")

SC_ALL = '\n'.join([C.IMM, C.ALU, C.RF, C.BRCMP, C.MAINDEC, C.ALUDEC, C.SC_TOP])


def sc_design(maindec=None, aludec=None, top=None):
    return '\n'.join([C.IMM, C.ALU, C.RF, C.BRCMP, maindec or C.MAINDEC, aludec or C.ALUDEC, top or C.SC_TOP])


# ---------------------------------------------------------------- main decoder
MD_BAD = C.MAINDEC
MD_BAD = once(MD_BAD, "7'b0100011: begin alusrc = 1; memwrite = 1; immsrc = 3'd1; end", "7'b0100011: begin alusrc = 1; immsrc = 3'd1; end")
MD_BAD = once(MD_BAD, "7'b1101111: begin regwrite = 1; jump = 1; resultsrc = 2'd2; immsrc = 3'd4; end", "7'b1101111: begin regwrite = 1; jump = 1; resultsrc = 2'd0; immsrc = 3'd4; end")
MD_BAD = once(MD_BAD, "7'b0010111: begin regwrite = 1; alusrc = 1; asrc = 2'd1; immsrc = 3'd3; end", "7'b0010111: begin regwrite = 1; alusrc = 1; asrc = 2'd0; immsrc = 3'd3; end")
MD_BAD = MD_BAD.replace("// Main decoder", "// TODO: three instructions get the wrong control signals (sw, jal, auipc). Compare with the control table.\n// Main decoder", 1)

# (regwrite, alusrc, memwrite, branch, jump, jalr, resultsrc, asrc, aluop, immsrc)
MDTAB = [("lw", 0b0000011, (1, 1, 0, 0, 0, 0, 1, 0, 0, 0)), ("sw", 0b0100011, (0, 1, 1, 0, 0, 0, 0, 0, 0, 1)),
         ("R-type", 0b0110011, (1, 0, 0, 0, 0, 0, 0, 0, 2, 0)), ("I-type ALU", 0b0010011, (1, 1, 0, 0, 0, 0, 0, 0, 2, 0)),
         ("branch", 0b1100011, (0, 0, 0, 1, 0, 0, 0, 0, 0, 2)), ("jal", 0b1101111, (1, 0, 0, 0, 1, 0, 2, 0, 0, 4)),
         ("jalr", 0b1100111, (1, 1, 0, 0, 0, 1, 2, 0, 0, 0)), ("lui", 0b0110111, (1, 1, 0, 0, 0, 0, 0, 2, 0, 3)),
         ("auipc", 0b0010111, (1, 1, 0, 0, 0, 0, 0, 1, 0, 3))]


def md_tb():
    rows = '\n'.join("    T[%d] = {7'b%s, 1'b%d,1'b%d,1'b%d,1'b%d,1'b%d,1'b%d, 2'd%d,2'd%d,2'd%d, 3'd%d}; N[%d] = \"%s\";" % ((i, format(t[1], '07b')) + t[2] + (i, t[0].ljust(10))) for i, t in enumerate(MDTAB))
    n = len(MDTAB)
    return f"""module tb;
  reg [6:0] op; wire regwrite, alusrc, memwrite, branch, jump, jalr; wire [1:0] resultsrc, asrc, aluop; wire [2:0] immsrc;
  reg [21:0] T [0:{n - 1}]; reg [8*10-1:0] N [0:{n - 1}];
  integer i, errors = 0;
  reg [6:0] eop2; reg [5:0] ef; reg [5:0] eg; reg [2:0] ei;
  rv_maindec dut (op, regwrite, alusrc, memwrite, branch, jump, jalr, resultsrc, asrc, aluop, immsrc);
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
{rows}
    for (i = 0; i < {n}; i = i + 1) begin
      {{eop2, ef, eg, ei}} = T[i]; op = eop2; #5;
      if ({{regwrite, alusrc, memwrite, branch, jump, jalr, resultsrc, asrc, aluop, immsrc}} === {{ef, eg, ei}})
        $display("%0s ok", N[i]);
      else begin
        errors = errors + 1;
        $display("%0s  <-- regwrite alusrc memwrite branch jump jalr = %b%b%b%b%b%b (expected %b)  resultsrc asrc aluop = %0d %0d %0d (expected %b)  immsrc = %0d (expected %0d)",
                 N[i], regwrite, alusrc, memwrite, branch, jump, jalr, ef, resultsrc, asrc, aluop, eg, immsrc, ei);
      end
    end
    if (errors == 0) $display("PASS: all {n} instruction classes get the right control signals");
    else $display("FAIL: %0d of {n} instruction classes are wrong", errors);
    $finish;
  end
endmodule
"""


MD_TABLE = """<table class="mm"><tr><th>Instr</th><th>regwrite</th><th>alusrc</th><th>memwrite</th><th>branch</th><th>jump</th><th>jalr</th><th>resultsrc</th><th>asrc</th><th>aluop</th><th>immsrc</th></tr>""" + ''.join(
    "<tr><td>%s</td>%s</tr>" % (t[0], ''.join("<td>%d</td>" % v for v in t[2])) for t in MDTAB) + """</table>
<p>resultsrc: 0 ALU, 1 memory, 2 PC+4. asrc: 0 rs1, 1 PC, 2 zero. aluop: 0 add, 1 sub, 2 decode funct. immsrc: 0 I, 1 S, 2 B, 3 U, 4 J.</p>"""

# ---------------------------------------------------------------- ALU decoder
AD_BAD = C.ALUDEC
AD_BAD = once(AD_BAD, "3'b000: alucontrol = (opb5 & funct7b5) ? 4'd1 : 4'd0;", "3'b000: alucontrol = funct7b5 ? 4'd1 : 4'd0;")
AD_BAD = once(AD_BAD, "3'b101: alucontrol = funct7b5 ? 4'd9 : 4'd8;", "3'b101: alucontrol = funct7b5 ? 4'd8 : 4'd9;")
AD_BAD = once(AD_BAD, "3'b011: alucontrol = 4'd6;", "3'b011: alucontrol = 4'd5;")
AD_BAD = AD_BAD.replace("// ALU decoder.", "// TODO: sub vs addi, sra vs srl and sltu are decoded wrong.\n// ALU decoder.", 1)


def ad_tb():
    T_ = []
    f3map = {1: 7, 2: 5, 3: 6, 4: 4, 6: 3, 7: 2}
    for aluop in range(3):
        for opb5 in (0, 1):
            for f3 in range(8):
                for f7 in (0, 1):
                    if aluop == 0: e = 0
                    elif aluop == 1: e = 1
                    elif f3 == 0: e = 1 if (opb5 and f7) else 0
                    elif f3 == 5: e = 9 if f7 else 8
                    else: e = f3map[f3]
                    T_.append((aluop, opb5, f3, f7, e))
    n = len(T_)
    v = '\n'.join("    A[%d] = {2'd%d, 1'b%d, 3'd%d, 1'b%d, 4'd%d};" % ((i,) + t) for i, t in enumerate(T_))
    return f"""module tb;
  reg [1:0] aluop; reg opb5, funct7b5; reg [2:0] funct3; wire [3:0] alucontrol;
  reg [10:0] A [0:{n - 1}]; reg [3:0] e; integer i, errors = 0;
  rv_aludec dut (.opb5(opb5), .funct3(funct3), .funct7b5(funct7b5), .aluop(aluop), .alucontrol(alucontrol));
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
{v}
    for (i = 0; i < {n}; i = i + 1) begin
      {{aluop, opb5, funct3, funct7b5, e}} = A[i]; #2;
      if (alucontrol !== e) begin errors = errors + 1;
        if (errors <= 8) $display("aluop=%0d opb5=%b funct3=%b funct7b5=%b -> alucontrol %0d  <-- expected %0d", aluop, opb5, funct3, funct7b5, alucontrol, e); end
    end
    if (errors == 0) $display("PASS: the ALU decoder is right for all {n} input combinations");
    else $display("FAIL: %0d of {n} combinations are wrong", errors);
    $finish;
  end
endmodule
"""


# ---------------------------------------------------------------- lui + xor (Harris lab 13 idea)
MD_NOLUI = C.MAINDEC
MD_NOLUI = once(MD_NOLUI, "      7'b0110111: begin regwrite = 1; alusrc = 1; asrc = 2'd2; immsrc = 3'd3; end                // lui\n",
                "      // TODO 1: add lui here. It writes a register, uses the immediate (U-type) and the ALU must add it to ZERO (asrc = 2).\n")
AD_NOXOR = C.ALUDEC
AD_NOXOR = once(AD_NOXOR, "          3'b100: alucontrol = 4'd4;                               // xor\n",
                "          // TODO 2: xor / xori is missing here (the ALU itself already knows alucontrol 4)\n")
LUIXOR = """
        li   x4, 0x200
        lui  x1, 0x12345
        addi x1, x1, 0x678      # x1 = 0x12345678
        li   x2, 0xF0F
        xor  x3, x1, x2         # R-type xor
        sw   x1, 0(x4)
        sw   x3, 4(x4)
        xori x5, x2, -1         # I-type xor = bitwise NOT
        sw   x5, 8(x4)
        lui  x6, 0xFFFFF        # upper bits only
        sw   x6, 12(x4)
        lui  x7, 0x00001
        xor  x7, x7, x6
        sw   x7, 16(x4)
done:   j done
"""
LUIXOR_L = ['lui + addi', 'xor (R-type)', 'xori -1 (NOT)', 'lui 0xFFFFF', 'lui then xor']

# ---------------------------------------------------------------- jal / jalr
TOP_BADJ = C.SC_TOP
TOP_BADJ = once(TOP_BADJ, "assign result = (resultsrc == 2'd1) ? readdata : (resultsrc == 2'd2) ? pcplus4 : aluout;", "assign result = (resultsrc == 2'd1) ? readdata : aluout;")
TOP_BADJ = once(TOP_BADJ, "assign pcnext = jalr ? (aluout & 32'hFFFFFFFE) : ((branch & taken) | jump) ? pctarget : pcplus4;", "assign pcnext = jalr ? pctarget : ((branch & taken) | jump) ? pctarget : pcplus4;")
TOP_BADJ = TOP_BADJ.replace("// Single-cycle RV32I", "// TODO: jal and jalr do not work: the link register gets the wrong value, and jalr jumps to the wrong place.\n// Single-cycle RV32I", 1)

LABS = [
dict(id="rv-maindec", title="Main decoder: the control table",
 problem="The main decoder turns the 7-bit opcode into the control signals of the single-cycle datapath. Three rows of the control table are wrong: sw, jal and auipc.",
 tasks=["Compare each case line of rv_maindec with the table above.", "Fix the three wrong rows. Think about what each signal does: does sw write memory? what does jal put in rd? what does auipc add to the immediate?", "Run: every instruction class is compared with the table."],
 learn="The whole single-cycle processor is a datapath plus this table. Adding an instruction means adding one row and, if needed, one datapath option.",
 html=MD_TABLE, design=MD_BAD, sol=C.MAINDEC, tb=md_tb(),
 quiz=[dict(q="What does auipc add to the immediate?", options=["rs1", "PC", "zero", "PC + 4"], answer=1, explain="auipc rd, imm puts PC + (imm << 12) in rd, which is how position-independent code finds addresses."),
       dict(q="Which value does jal write into rd?", options=["The jump target", "PC + 4", "PC", "The immediate"], answer=1, explain="jal links: rd gets the address of the next instruction so the callee can return.")]),

dict(id="rv-aludec", title="ALU decoder: funct3 and funct7",
 problem="The ALU decoder picks the ALU operation from aluop, funct3 and bit 5 of funct7. Three decodings are wrong: addi acts like sub, srl and sra are swapped, and sltu acts like slt.",
 tasks=["Read the comments: sub needs BOTH an R-type opcode (opb5) and funct7 bit 5.", "Fix the three lines. For shifts, funct7 bit 5 = 1 means arithmetic (sra).", "Run: all 96 input combinations are checked."],
 learn="addi x1, x2, -1000 has bit 30 set by its immediate, yet it is an add. That is why the decoder also looks at opcode bit 5 before choosing sub.",
 design=AD_BAD, sol=C.ALUDEC, tb=ad_tb(),
 quiz=[dict(q="Why does the ALU decoder look at opb5 for funct3 = 000?", options=["Because addi immediates can have bit 30 set", "To detect loads", "To select shifts", "It is only needed for jal"], answer=0, explain="Only the R-type opcode has opb5 = 1; an addi with a negative immediate also has instr[30] = 1 but must still add."),
       dict(q="What distinguishes srli from srai?", options=["funct3", "Bit 30 of the instruction", "The opcode", "The shift amount"], answer=1, explain="Both use funct3 = 101; bit 30 (funct7 bit 5) selects arithmetic.")]),

dict(id="rv-sc-luixor", title="Extend the processor: lui and xor",
 problem="The single-cycle processor is complete except for two things: the main decoder has no lui and the ALU decoder does not know xor (although the ALU itself does). Extend the control logic so the program at the bottom of the testbench runs. This is the classic Harris and Harris exercise, rebuilt with our own program.",
 tasks=["TODO 1 in rv_maindec: add the lui row (regwrite, alusrc, asrc = 2 so the ALU adds the immediate to zero, immsrc = 3).", "TODO 2 in rv_aludec: add xor (funct3 = 100) to alucontrol 4.", "Run: five results are compared with the reference model. Open the waveform to follow lui through the datapath."],
 learn="A new instruction often needs no new hardware: lui reuses the ALU as 0 + imm, xor reuses the existing xor unit and only needs decoding. Control is where the ISA lives.",
 design=sc_design(MD_NOLUI, AD_NOXOR), sol=sc_design(),
 tb=T.core_tb('sc', LUIXOR, LUIXOR_L, 200, 'rv_sc'),
 quiz=[dict(q="How does lui rd, imm reuse the ALU?", options=["It adds imm to rs1", "It adds the immediate to zero", "It shifts rs1", "It bypasses the ALU"], answer=1, explain="asrc = 2 feeds zero into the ALU, so the result is 0 + imm (U-type, already shifted left by 12)."),
       dict(q="After xori x5, x2, -1 what is x5?", options=["x2 + 1", "The bitwise NOT of x2", "0", "-x2"], answer=1, explain="XOR with all ones flips every bit. RISC-V has no NOT instruction: not rd, rs is xori rd, rs, -1.")]),

dict(id="rv-sc-jump", title="jal, jalr and the link register",
 problem="Function calls need jal (jump and link) and jalr (return through a register). In this core the link register gets the ALU result instead of PC+4, and jalr jumps to the PC-relative target instead of rs1 + imm.",
 tasks=["Fix the write-back mux: resultsrc = 2 selects PC+4.", "Fix pcnext for jalr: the target is the ALU result with bit 0 cleared.", "Run: a program calls a function with jal and returns with jalr."],
 learn="jal rd, off is a PC-relative jump; jalr rd, rs1, off jumps to a register plus offset. A call is jal ra, f and a return is jalr x0, ra, 0.",
 design=sc_design(top=TOP_BADJ), sol=sc_design(), tb=T.core_tb('sc', T.FULL, T.FULL_LABELS, 300, 'rv_sc'),
 quiz=[dict(q="What does ret expand to?", options=["jal ra, 0", "jalr x0, ra, 0", "jal x0, ra", "j ra"], answer=1, explain="ret is the pseudo-instruction jalr x0, ra, 0: jump to the address in ra and discard the link."),
       dict(q="Why is bit 0 of the jalr target cleared?", options=["Instructions are at least 2-byte aligned, so bit 0 must be 0", "To keep it signed", "To mark compressed code", "For speed"], answer=0, explain="The spec clears the lowest bit of rs1 + imm before jumping.")]),
]
