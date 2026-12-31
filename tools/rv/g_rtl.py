"""Write-the-RTL labs for RISC-V blocks: each starter is the verified solution with ONE module's body removed."""
import re, importlib
G = ("rv-rtl", "Write the RISC-V RTL")

def blank(sol, mod, hint):
    m = re.search(r'((?:^//[^\n]*\n)*)(^module\s+%s\b.*?^endmodule)' % mod, sol, re.M | re.S)
    assert m, mod
    block = m.group(2)
    k = block.index(');') + 2
    new = block[:k] + "\n  // WRITE THIS MODULE: " + hint + "\n  // (the outputs are not driven yet, so the testbench cannot pass)\nendmodule"
    return sol.replace(block, new, 1)

def get(modname, lid):
    g = importlib.import_module(modname)
    return [l for l in g.LABS if l['id'] == lid][0]

SPECS = [
 ("rv-w-fields", "g_isa", "rv-fields", "rv_fields", "Write it: instruction field splitter",
  "Write the module that slices a 32-bit instruction into opcode, rd, funct3, rs1, rs2 and funct7 and names its format (R, I, S, B, U, J).",
  ["Use the format table: each field is a fixed range of bits.", "Decode the opcode to a format number in an always @* block, with a default.", "Run: a mix of instructions of every format is checked."],
  "Every RISC-V decoder starts here. Because the fields sit in the same place in every format, hardware can read rs1 and rs2 before it even knows the instruction type.",
  "slice instr into the fields and decode the opcode into fmt",
  [("Where is rs1 in every format that has it?", ["Bits 19:15", "Bits 24:20", "Bits 11:7", "Bits 31:27"], 0, "rs1 is always instr[19:15]."), ("How many bits is the opcode?", ["7", "5", "6", "10"], 0, "opcode is instr[6:0].")]),
 ("rv-w-imm", "g_isa", "rv-imm", "rv_imm", "Write it: immediate generator",
  "Write the immediate generator for the I, S, B, U and J formats, with sign extension.",
  ["Pick the bits for each format from the table: B and J are scrambled.", "Sign extend from instr[31].", "Run: random instructions of each type are checked."],
  "The scrambled immediates keep instr[31] as the sign bit in every format, so sign extension is the same wire everywhere.",
  "build the immediate for immsrc = I, S, B, U, J (sign extend from instr[31])",
  [("Which instruction bit is the sign bit of every immediate?", ["instr[31]", "instr[0]", "instr[20]", "instr[12]"], 0, "All formats keep the sign in bit 31."), ("What is the lowest bit of a B-type offset?", ["Always 0", "instr[7]", "instr[20]", "Always 1"], 0, "Branch targets are 2-byte aligned, so bit 0 is implicit zero.")]),
 ("rv-w-alu", "g_isa", "rv-alu", "rv_alu", "Write it: the ALU",
  "Write the ALU with add, sub, and, or, xor, slt, sltu, sll, srl and sra, plus the zero flag.",
  ["Use a case on alucontrol.", "Signed compare needs $signed, arithmetic shift needs >>>.", "Run: random operands for every operation."],
  "slt and sltu use the same operands and give different answers. sra keeps the sign, srl shifts in zeros.",
  "implement all ten operations with a case on alucontrol, and the zero flag",
  [("Which operator is the arithmetic right shift in Verilog?", [">>>", ">>", "<<", ">="], 0, ">>> on a signed value shifts in the sign bit."), ("What does slt return?", ["1 if a < b signed, else 0", "a - b", "The larger number", "1 if a == b"], 0, "It writes a single bit result.")]),
 ("rv-w-regfile", "g_isa", "rv-regfile", "rv_regfile", "Write it: the 32-register file",
  "Write the RISC-V register file: 32 registers, two read ports, one write port, x0 is always 0.",
  ["Declare reg [31:0] rf [0:31].", "Write on the clock edge when we is high and the address is not 0.", "Read combinationally and return 0 for address 0."],
  "Reads are asynchronous so the ALU can use them in the same cycle; writes happen at the clock edge.",
  "32 x 32 registers, two combinational read ports, one clocked write port, x0 reads 0",
  [("Why is x0 hard-wired to zero?", ["It gives a free constant and a place to discard results", "To save a flop", "It holds the PC", "It is reserved for the stack"], 0, "Many pseudo-instructions rely on it."), ("When does the write port update the register?", ["At the clock edge", "Immediately", "At reset only", "When read"], 0, "Writes are synchronous.")]),
 ("rv-w-branch", "g_isa", "rv-branch", "rv_brcmp", "Write it: branch comparator",
  "Write the comparator that decides whether beq, bne, blt, bge, bltu or bgeu is taken, from funct3.",
  ["funct3 selects the condition.", "blt and bge are signed, bltu and bgeu unsigned.", "Run: random operand pairs for every condition."],
  "A branch is taken or not; the target is computed separately. Signed and unsigned compares only differ in the cast.",
  "taken = condition selected by funct3",
  [("Which funct3 pair differs only in signedness?", ["blt and bltu", "beq and bne", "bge and beq", "blt and bne"], 0, "bltu is the unsigned version of blt."), ("What does bne test?", ["a != b", "a == b", "a < b", "a >= b"], 0, "Branch if not equal.")]),
 ("rv-w-lsu", "g_isa", "rv-lsu", "rv_lsu", "Write it: load / store unit",
  "Write the unit that sits between the core and a word memory: byte enables and data lanes for stores, extraction and sign extension for loads.",
  ["Stores: shift the data to the right byte lane and set the byte enables.", "Loads: pick the byte or half-word from the address low bits.", "Run: every size and alignment is checked."],
  "Memories are word wide. The load/store unit is what makes lb, lh, sb and sh work on top of them.",
  "byte enables and store data lanes for sb/sh/sw; lane select, sign or zero extension for loads",
  [("What does lbu do differently from lb?", ["Zero extends the byte", "Sign extends it", "Loads a word", "Stores a byte"], 0, "lbu zero extends."), ("A store half-word at address 2 enables which bytes?", ["Bytes 2 and 3", "Bytes 0 and 1", "Byte 3 only", "All four"], 0, "Half-word at offset 2 uses the upper lanes.")]),
 ("rv-w-maindec", "g_sc", "rv-maindec", "rv_maindec", "Write it: main decoder",
  "Write the main control decoder: from the opcode, produce the control signals of the single-cycle processor.",
  ["Make a table: one row per opcode, one column per control signal.", "Use a case on opcode with a default.", "Run: every instruction type is checked."],
  "The control unit is a lookup table. Writing it carefully, with a default row, is most of the work in the single-cycle design.",
  "a case on the opcode that sets every control output for R, I, lw, sw, branch, jal, jalr, lui, auipc",
  [("Why a default in the decoder case?", ["Illegal opcodes must not write state", "Speed", "It is required syntax", "For the clock"], 0, "Unknown opcodes should not change registers or memory."), ("Which signal enables a data-memory write?", ["memwrite", "regwrite", "alusrc", "jump"], 0, "Only stores set memwrite.")]),
 ("rv-w-aludec", "g_sc", "rv-aludec", "rv_aludec", "Write it: ALU decoder",
  "Write the second-level decoder: from aluop, funct3 and funct7 bit 5, choose the ALU operation.",
  ["aluop 0 is add, 1 is sub, 2 means look at the function bits.", "funct7[5] separates add from sub and srl from sra.", "Careful: for I-type instructions that bit is part of the immediate (except for shifts)."],
  "Two-level decoding keeps the main decoder small: the main decoder says 'use the function bits' and this block does it.",
  "alucontrol from aluop, funct3, and the funct7 bit, including the add/sub and srl/sra split",
  [("Which funct3 value is shared by add and sub?", ["000", "001", "010", "111"], 0, "funct7[5] tells add from sub."), ("Why use two decoder levels?", ["It keeps the main decoder small", "It is faster", "It uses fewer flops", "It is required by RISC-V"], 0, "The ALU decoder handles the function-bit detail.")]),
 ("rv-w-sc", "g_sc", "rv-sc-luixor", "rv_sc", "Write it: wire up the single-cycle core",
  "All the blocks exist: decoders, ALU, register file, immediate generator, comparator. Wire them into the single-cycle processor: PC register, next-PC mux, operand muxes and the write-back mux.",
  ["Draw the datapath first and name every wire.", "PC + 4 or PC + immediate (branch and jal) or the ALU result (jalr).", "Run: a test program executes and its results are compared."],
  "A processor is mostly wiring. Once every block is verified, the top level is where the instruction set turns into behaviour.",
  "instantiate the blocks and add the PC register, next-PC mux, ALU operand muxes and result mux",
  [("Which value does the PC take after a taken branch?", ["PC + immediate", "PC + 4", "rs1", "0"], 0, "The branch target is the PC plus the B immediate."), ("What does the result mux choose between?", ["ALU result, memory data and PC + 4", "rs1 and rs2", "Opcode and funct3", "Only the ALU result"], 0, "lw loads memory, jal/jalr link PC + 4, the rest use the ALU.")]),
 ("rv-w-mcfsm", "g_mp", "rv-mc-fsm", "rv_mc_ctrl", "Write it: multicycle controller FSM",
  "Write the controller of the multicycle processor as a finite state machine: fetch, decode, execute, memory, write-back states and their control outputs.",
  ["Start from the state diagram: fetch, decode, then a path per instruction class.", "Use a state register and next-state logic in separate blocks.", "Run: a test program runs on the multicycle core and results are compared."],
  "The multicycle design reuses one ALU and one memory by taking several cycles per instruction. The FSM is what orders those steps.",
  "state register, next-state logic and the control outputs for every state",
  [("Why does a multicycle CPU need an FSM?", ["Each instruction takes several ordered steps", "To make it faster", "To save a register file", "For the reset"], 0, "The FSM sequences fetch, decode, execute and so on."), ("What is the first state after reset?", ["Fetch", "Writeback", "Decode", "Memory"], 0, "Every instruction starts with fetch.")]),
 ("rv-w-fwd", "g_mp", "rv-fwd", "rv_fwd", "Write it: forwarding unit",
  "Write the forwarding unit of the pipeline: send the result from the MEM or WB stage straight to the ALU inputs instead of waiting for the register file.",
  ["Compare rs1 and rs2 of the EX stage with rd of MEM and WB.", "MEM has priority over WB (it is the newer value).", "Never forward from x0 and only when that stage writes a register."],
  "Forwarding removes most data-hazard stalls. The priority rule is the part everybody gets wrong.",
  "forwarda / forwardb: 2'b10 from MEM, 2'b01 from WB, else 2'b00; never for x0",
  [("If both MEM and WB match, which is used?", ["MEM, the newer value", "WB", "Either", "The register file"], 0, "MEM holds the most recent result."), ("Why check that the register is not x0?", ["x0 is always zero and must not be overridden", "Speed", "It is a flag", "Area"], 0, "Forwarding into x0 would give a non-zero operand.")]),
 ("rv-w-hazctl", "g_mp", "rv-loaduse", "rv_hazctl", "Write it: stall and flush control",
  "Write the hazard controller: stall the front of the pipeline for one cycle on a load-use hazard, and flush the two wrong-path instructions after a taken branch or jump.",
  ["Load-use: a load in EX whose rd matches rs1 or rs2 in ID.", "Stall holds PC and IF/ID and inserts a bubble in ID/EX.", "A taken branch or jump flushes IF/ID and ID/EX."],
  "Forwarding cannot help a load that is still reading memory. One bubble is the cheapest fix.",
  "stall, flush outputs for load-use and taken branch / jump",
  [("How many bubbles does a load-use hazard need with forwarding?", ["One", "Zero", "Two", "Three"], 0, "The loaded data can be forwarded from WB one cycle later."), ("How many instructions are wrong after a taken branch resolved in EX?", ["Two", "One", "Three", "Zero"], 0, "The two instructions fetched after it must be flushed.")]),
]

LABS = []
for lid, mod, src, module, title, problem, tasks, learn, hint, q in SPECS:
    s = get(mod, src)
    LABS.append(dict(id=lid, title=title, problem=problem, tasks=tasks, learn=learn,
                     design=blank(s['sol'], module, hint), sol=s['sol'], tb=s['tb'],
                     html=s.get('html', ''),
                     quiz=[dict(q=a, options=b, answer=c, explain=d) for a, b, c, d in q]))
