"""Correct (solution) Verilog for the RISC-V labs. Starters are made by breaking these texts on purpose (see g_*.py).
All modules are plain Verilog-2005 style so they run on the Icarus Verilog in the browser."""

IMM = """// Immediate generator. immsrc: 0 = I, 1 = S, 2 = B, 3 = U, 4 = J
module rv_imm (input [31:0] i, input [2:0] immsrc, output reg [31:0] imm);
  always @* begin
    case (immsrc)
      3'd0: imm = {{20{i[31]}}, i[31:20]};                                       // I-type
      3'd1: imm = {{20{i[31]}}, i[31:25], i[11:7]};                              // S-type
      3'd2: imm = {{19{i[31]}}, i[31], i[7], i[30:25], i[11:8], 1'b0};           // B-type
      3'd3: imm = {i[31:12], 12'b0};                                             // U-type
      3'd4: imm = {{11{i[31]}}, i[31], i[19:12], i[20], i[30:21], 1'b0};         // J-type
      default: imm = 32'b0;
    endcase
  end
endmodule
"""

ALU = """// ALU. alucontrol: 0 add, 1 sub, 2 and, 3 or, 4 xor, 5 slt, 6 sltu, 7 sll, 8 srl, 9 sra
module rv_alu (input [31:0] a, b, input [3:0] ctl, output reg [31:0] y);
  always @* begin
    case (ctl)
      4'd0: y = a + b;
      4'd1: y = a - b;
      4'd2: y = a & b;
      4'd3: y = a | b;
      4'd4: y = a ^ b;
      4'd5: y = {31'b0, $signed(a) < $signed(b)};
      4'd6: y = {31'b0, a < b};
      4'd7: y = a << b[4:0];
      4'd8: y = a >> b[4:0];
      4'd9: y = $signed(a) >>> b[4:0];
      default: y = 32'b0;
    endcase
  end
endmodule
"""

RF = """// Register file: two read ports, one write port, x0 always reads 0
module rv_regfile (input clk, we, input [4:0] a1, a2, a3, input [31:0] wd, output [31:0] rd1, rd2);
  reg [31:0] r [0:31];
  integer k;
  initial for (k = 0; k < 32; k = k + 1) r[k] = 32'b0;
  always @(posedge clk) if (we && a3 != 5'd0) r[a3] <= wd;
  assign rd1 = (a1 != 5'd0) ? r[a1] : 32'b0;
  assign rd2 = (a2 != 5'd0) ? r[a2] : 32'b0;
endmodule
"""

BRCMP = """// Branch comparator: taken = 1 when the branch condition (funct3) is true
module rv_brcmp (input [31:0] a, b, input [2:0] funct3, output reg taken);
  always @* begin
    case (funct3)
      3'b000: taken = (a == b);                    // beq
      3'b001: taken = (a != b);                    // bne
      3'b100: taken = ($signed(a) <  $signed(b));  // blt
      3'b101: taken = ($signed(a) >= $signed(b));  // bge
      3'b110: taken = (a <  b);                    // bltu
      3'b111: taken = (a >= b);                    // bgeu
      default: taken = 1'b0;
    endcase
  end
endmodule
"""

MAINDEC = """// Main decoder (single cycle). resultsrc: 0 ALU, 1 memory, 2 PC+4. asrc: 0 rs1, 1 PC, 2 zero.
module rv_maindec (input [6:0] op, output reg regwrite, alusrc, memwrite, branch, jump, jalr,
                   output reg [1:0] resultsrc, asrc, aluop, output reg [2:0] immsrc);
  always @* begin
    regwrite = 0; alusrc = 0; memwrite = 0; branch = 0; jump = 0; jalr = 0;
    resultsrc = 2'd0; asrc = 2'd0; aluop = 2'd0; immsrc = 3'd0;
    case (op)
      7'b0000011: begin regwrite = 1; alusrc = 1; resultsrc = 2'd1; immsrc = 3'd0; end           // lw
      7'b0100011: begin alusrc = 1; memwrite = 1; immsrc = 3'd1; end                            // sw
      7'b0110011: begin regwrite = 1; aluop = 2'd2; end                                          // R-type
      7'b0010011: begin regwrite = 1; alusrc = 1; aluop = 2'd2; immsrc = 3'd0; end               // I-type ALU
      7'b1100011: begin branch = 1; immsrc = 3'd2; end                                           // branches
      7'b1101111: begin regwrite = 1; jump = 1; resultsrc = 2'd2; immsrc = 3'd4; end             // jal
      7'b1100111: begin regwrite = 1; alusrc = 1; jalr = 1; resultsrc = 2'd2; immsrc = 3'd0; end // jalr
      7'b0110111: begin regwrite = 1; alusrc = 1; asrc = 2'd2; immsrc = 3'd3; end                // lui
      7'b0010111: begin regwrite = 1; alusrc = 1; asrc = 2'd1; immsrc = 3'd3; end                // auipc
      default: ;
    endcase
  end
endmodule
"""

ALUDEC = """// ALU decoder. aluop: 0 add (address / lui / auipc), 1 sub, 2 look at funct3 and funct7 bit 5
module rv_aludec (input opb5, input [2:0] funct3, input funct7b5, input [1:0] aluop, output reg [3:0] alucontrol);
  always @* begin
    case (aluop)
      2'd0: alucontrol = 4'd0;
      2'd1: alucontrol = 4'd1;
      default: begin
        case (funct3)
          3'b000: alucontrol = (opb5 & funct7b5) ? 4'd1 : 4'd0;   // sub only for R-type with funct7 bit 5
          3'b001: alucontrol = 4'd7;                               // sll
          3'b010: alucontrol = 4'd5;                               // slt
          3'b011: alucontrol = 4'd6;                               // sltu
          3'b100: alucontrol = 4'd4;                               // xor
          3'b101: alucontrol = funct7b5 ? 4'd9 : 4'd8;             // sra : srl
          3'b110: alucontrol = 4'd3;                               // or
          3'b111: alucontrol = 4'd2;                               // and
        endcase
      end
    endcase
  end
endmodule
"""

SC_TOP = """// Single-cycle RV32I processor (lw/sw only for memory). Memories live in the testbench.
module rv_sc (input clk, reset, output reg [31:0] pc, input [31:0] instr,
              output memwrite, output [31:0] aluout, writedata, input [31:0] readdata);
  wire regwrite, alusrc, branch, jump, jalr, taken;
  wire [1:0] resultsrc, asrc, aluop;
  wire [2:0] immsrc;
  wire [3:0] alucontrol;
  wire [31:0] imm, rd1, rd2, srca, srcb, result, pcplus4, pctarget, pcnext;
  rv_maindec md (instr[6:0], regwrite, alusrc, memwrite, branch, jump, jalr, resultsrc, asrc, aluop, immsrc);
  rv_aludec  ad (instr[5], instr[14:12], instr[30], aluop, alucontrol);
  rv_imm     ig (instr, immsrc, imm);
  rv_regfile rf (clk, regwrite, instr[19:15], instr[24:20], instr[11:7], result, rd1, rd2);
  assign srca = (asrc == 2'd1) ? pc : (asrc == 2'd2) ? 32'b0 : rd1;
  assign srcb = alusrc ? imm : rd2;
  rv_alu     alu (srca, srcb, alucontrol, aluout);
  rv_brcmp   bc (rd1, rd2, instr[14:12], taken);
  assign writedata = rd2;
  assign pcplus4  = pc + 32'd4;
  assign pctarget = pc + imm;
  assign pcnext = jalr ? (aluout & 32'hFFFFFFFE) : ((branch & taken) | jump) ? pctarget : pcplus4;
  always @(posedge clk) pc <= reset ? 32'b0 : pcnext;
  assign result = (resultsrc == 2'd1) ? readdata : (resultsrc == 2'd2) ? pcplus4 : aluout;
endmodule
"""

# ---------------------------------------------------------------- multicycle
MC_CTRL = """// Multicycle controller: a finite state machine (Harris & Harris style).
// alusrca: 0 PC, 1 OldPC, 2 A.  alusrcb: 0 B, 1 immediate, 2 the constant 4.  resultsrc: 0 ALUOut, 1 Data, 2 ALUResult.
module rv_mc_ctrl (input clk, reset, input [6:0] op, input [2:0] funct3, input funct7b5, input zero,
                   output [2:0] immsrc, output reg [1:0] alusrca, alusrcb, resultsrc, output reg adrsrc,
                   output [3:0] alucontrol, output reg irwrite, output pcwrite, output reg regwrite, memwrite);
  localparam FETCH = 4'd0, DECODE = 4'd1, MEMADR = 4'd2, MEMREAD = 4'd3, MEMWB = 4'd4, MEMWRITE = 4'd5,
             EXECUTER = 4'd6, EXECUTEI = 4'd7, ALUWB = 4'd8, BEQ = 4'd9, JAL = 4'd10;
  reg [3:0] state, nextstate;
  reg branch, pcupdate; reg [1:0] aluop;
  always @(posedge clk) if (reset) state <= FETCH; else state <= nextstate;
  // ---- next state
  always @* begin
    case (state)
      FETCH:    nextstate = DECODE;
      DECODE:   case (op)
                  7'b0000011, 7'b0100011: nextstate = MEMADR;     // lw, sw
                  7'b0110011:             nextstate = EXECUTER;   // R-type
                  7'b0010011:             nextstate = EXECUTEI;   // I-type ALU
                  7'b1101111:             nextstate = JAL;        // jal
                  7'b1100011:             nextstate = BEQ;        // beq
                  default:                nextstate = FETCH;
                endcase
      MEMADR:   nextstate = (op == 7'b0000011) ? MEMREAD : MEMWRITE;
      MEMREAD:  nextstate = MEMWB;
      MEMWB:    nextstate = FETCH;
      MEMWRITE: nextstate = FETCH;
      EXECUTER: nextstate = ALUWB;
      EXECUTEI: nextstate = ALUWB;
      ALUWB:    nextstate = FETCH;
      BEQ:      nextstate = FETCH;
      JAL:      nextstate = ALUWB;
      default:  nextstate = FETCH;
    endcase
  end
  // ---- outputs of every state
  always @* begin
    adrsrc = 0; alusrca = 2'd0; alusrcb = 2'd0; resultsrc = 2'd0; aluop = 2'd0;
    irwrite = 0; pcupdate = 0; regwrite = 0; memwrite = 0; branch = 0;
    case (state)
      FETCH:    begin irwrite = 1; alusrca = 2'd0; alusrcb = 2'd2; aluop = 2'd0; resultsrc = 2'd2; pcupdate = 1; end
      DECODE:   begin alusrca = 2'd1; alusrcb = 2'd1; aluop = 2'd0; end
      MEMADR:   begin alusrca = 2'd2; alusrcb = 2'd1; aluop = 2'd0; end
      MEMREAD:  begin resultsrc = 2'd0; adrsrc = 1; end
      MEMWB:    begin resultsrc = 2'd1; regwrite = 1; end
      MEMWRITE: begin resultsrc = 2'd0; adrsrc = 1; memwrite = 1; end
      EXECUTER: begin alusrca = 2'd2; alusrcb = 2'd0; aluop = 2'd2; end
      EXECUTEI: begin alusrca = 2'd2; alusrcb = 2'd1; aluop = 2'd2; end
      ALUWB:    begin resultsrc = 2'd0; regwrite = 1; end
      BEQ:      begin alusrca = 2'd2; alusrcb = 2'd0; aluop = 2'd1; resultsrc = 2'd0; branch = 1; end
      JAL:      begin alusrca = 2'd1; alusrcb = 2'd2; aluop = 2'd0; resultsrc = 2'd0; pcupdate = 1; end
      default:  ;
    endcase
  end
  assign pcwrite = (branch & zero) | pcupdate;
  // the immediate format depends on the instruction class (op is stable while the instruction sits in IR)
  assign immsrc = (op == 7'b0100011) ? 3'd1 : (op == 7'b1100011) ? 3'd2 : (op == 7'b1101111) ? 3'd4 : 3'd0;
  rv_aludec ad (op[5], funct3, funct7b5, aluop, alucontrol);
endmodule
"""

MC_TOP = """// Multicycle RV32I subset (lw, sw, R-type, I-type ALU, beq, jal) with ONE unified memory.
module rv_mc (input clk, reset, output [31:0] adr, writedata, output memwrite, input [31:0] readdata);
  wire [2:0] immsrc; wire [1:0] alusrca, alusrcb, resultsrc; wire adrsrc, irwrite, pcwrite, regwrite;
  wire [3:0] alucontrol; wire zero;
  reg [31:0] pc, oldpc, instr, data, a, b, aluout;
  wire [31:0] imm, rd1, rd2, srca, srcb, aluresult, result;
  rv_mc_ctrl ctl (clk, reset, instr[6:0], instr[14:12], instr[30], zero, immsrc, alusrca, alusrcb, resultsrc,
                  adrsrc, alucontrol, irwrite, pcwrite, regwrite, memwrite);
  rv_imm     ig (instr, immsrc, imm);
  rv_regfile rf (clk, regwrite, instr[19:15], instr[24:20], instr[11:7], result, rd1, rd2);
  assign srca = (alusrca == 2'd0) ? pc : (alusrca == 2'd1) ? oldpc : a;
  assign srcb = (alusrcb == 2'd0) ? b  : (alusrcb == 2'd1) ? imm   : 32'd4;
  rv_alu alu (srca, srcb, alucontrol, aluresult);
  assign zero   = (aluresult == 32'b0);
  assign result = (resultsrc == 2'd0) ? aluout : (resultsrc == 2'd1) ? data : aluresult;
  assign adr = adrsrc ? result : pc;
  assign writedata = b;
  always @(posedge clk) begin
    if (reset) pc <= 32'b0; else if (pcwrite) pc <= result;
    if (irwrite) begin oldpc <= pc; instr <= readdata; end
    data <= readdata; a <= rd1; b <= rd2; aluout <= aluresult;
  end
endmodule
"""

# ---------------------------------------------------------------- pipeline
FWD = """// Forwarding unit (EX stage). forwarda/forwardb: 2'b00 register file value, 2'b01 forward from WB, 2'b10 forward from MEM.
module rv_fwd (input [4:0] rs1e, rs2e, rdm, rdw, input regwritem, regwritew,
               output reg [1:0] forwarda, forwardb);
  always @* begin
    forwarda = 2'b00; forwardb = 2'b00;
    if (rs1e != 5'd0 && rs1e == rdm && regwritem)      forwarda = 2'b10;   // MEM holds the newest value
    else if (rs1e != 5'd0 && rs1e == rdw && regwritew) forwarda = 2'b01;
    if (rs2e != 5'd0 && rs2e == rdm && regwritem)      forwardb = 2'b10;
    else if (rs2e != 5'd0 && rs2e == rdw && regwritew) forwardb = 2'b01;
  end
endmodule
"""

HAZCTL = """// Stall / flush control. A load in EX whose destination is read by the instruction in ID needs one bubble.
// A taken branch or a jump (pcsrce) resolved in EX throws away the two instructions fetched after it.
module rv_hazctl (input [4:0] rs1d, rs2d, rde, input loadE, pcsrce,
                  output stallf, stalld, flushd, flushe);
  wire lwstall = loadE && rde != 5'd0 && (rde == rs1d || rde == rs2d);
  assign stallf = lwstall;
  assign stalld = lwstall;
  assign flushd = pcsrce;
  assign flushe = lwstall | pcsrce;
endmodule
"""

PIPE_HAZ = """module rv_hazard (input [4:0] rs1d, rs2d, rs1e, rs2e, rde, rdm, rdw,
                  input regwritem, regwritew, loadE, pcsrce,
                  output [1:0] forwarda, forwardb, output stallf, stalld, flushd, flushe);
  rv_fwd    f (rs1e, rs2e, rdm, rdw, regwritem, regwritew, forwarda, forwardb);
  rv_hazctl h (rs1d, rs2d, rde, loadE, pcsrce, stallf, stalld, flushd, flushe);
endmodule
"""

PIPE_TOP = """// 5-stage pipelined RV32I (lw/sw only for memory). Memories live in the testbench.
module rv_pipe (input clk, reset, output [31:0] pcf, input [31:0] instrf,
                output memwritem, output [31:0] aluoutm, writedatam, input [31:0] readdatam);
  // ---------------- IF
  reg [31:0] pc; wire [31:0] pcnext, pcplus4f;
  wire stallf, stalld, flushd, flushe, pcsrce;
  wire [31:0] pctargete;
  assign pcf = pc; assign pcplus4f = pc + 32'd4;
  assign pcnext = pcsrce ? pctargete : pcplus4f;
  always @(posedge clk) if (reset) pc <= 32'b0; else if (!stallf) pc <= pcnext;
  // ---------------- IF/ID
  reg [31:0] instrd, pcd, pcplus4d;
  always @(posedge clk) begin
    if (reset || flushd) begin instrd <= 32'h00000013; pcd <= 32'b0; pcplus4d <= 32'b0; end
    else if (!stalld) begin instrd <= instrf; pcd <= pc; pcplus4d <= pcplus4f; end
  end
  // ---------------- ID
  wire regwrited, alusrcd, memwrited, branchd, jumpd, jalrd;
  wire [1:0] resultsrcd, asrcd, aluopd; wire [2:0] immsrcd; wire [3:0] alucontrold;
  wire [31:0] rd1d, rd2d, immd;
  wire regwritew; wire [4:0] rdw; wire [31:0] resultw;
  rv_maindec md (instrd[6:0], regwrited, alusrcd, memwrited, branchd, jumpd, jalrd, resultsrcd, asrcd, aluopd, immsrcd);
  rv_aludec  ad (instrd[5], instrd[14:12], instrd[30], aluopd, alucontrold);
  rv_imm     ig (instrd, immsrcd, immd);
  // register file writes in the first half of the cycle, so WB -> ID needs no extra forwarding
  reg [31:0] rfile [0:31]; integer k; initial for (k = 0; k < 32; k = k + 1) rfile[k] = 32'b0;
  always @(negedge clk) if (regwritew && rdw != 5'd0) rfile[rdw] <= resultw;
  assign rd1d = (instrd[19:15] != 5'd0) ? rfile[instrd[19:15]] : 32'b0;
  assign rd2d = (instrd[24:20] != 5'd0) ? rfile[instrd[24:20]] : 32'b0;
  // ---------------- ID/EX
  reg regwritee, alusrce, memwritee, branche, jumpe, jalre; reg [1:0] resultsrce, asrce; reg [3:0] alucontrole;
  reg [31:0] rd1e, rd2e, imme, pce, pcplus4e; reg [4:0] rs1e, rs2e, rde; reg [2:0] funct3e;
  always @(posedge clk) begin
    if (reset || flushe) begin
      regwritee <= 0; alusrce <= 0; memwritee <= 0; branche <= 0; jumpe <= 0; jalre <= 0;
      resultsrce <= 0; asrce <= 0; alucontrole <= 0; rd1e <= 0; rd2e <= 0; imme <= 0; pce <= 0; pcplus4e <= 0;
      rs1e <= 0; rs2e <= 0; rde <= 0; funct3e <= 0;
    end else begin
      regwritee <= regwrited; alusrce <= alusrcd; memwritee <= memwrited; branche <= branchd; jumpe <= jumpd; jalre <= jalrd;
      resultsrce <= resultsrcd; asrce <= asrcd; alucontrole <= alucontrold; rd1e <= rd1d; rd2e <= rd2d; imme <= immd;
      pce <= pcd; pcplus4e <= pcplus4d; rs1e <= instrd[19:15]; rs2e <= instrd[24:20]; rde <= instrd[11:7]; funct3e <= instrd[14:12];
    end
  end
  // ---------------- EX
  wire [1:0] forwarda, forwardb; wire [31:0] aluoutm_fwd, srcae_f, srcbe_f, srca, srcb, aluoute; wire takene;
  assign srcae_f = (forwarda == 2'b10) ? aluoutm_fwd : (forwarda == 2'b01) ? resultw : rd1e;
  assign srcbe_f = (forwardb == 2'b10) ? aluoutm_fwd : (forwardb == 2'b01) ? resultw : rd2e;
  assign srca = (asrce == 2'd1) ? pce : (asrce == 2'd2) ? 32'b0 : srcae_f;
  assign srcb = alusrce ? imme : srcbe_f;
  rv_alu   alu (srca, srcb, alucontrole, aluoute);
  rv_brcmp bc  (srcae_f, srcbe_f, funct3e, takene);
  assign pctargete = jalre ? (aluoute & 32'hFFFFFFFE) : (pce + imme);
  assign pcsrce = (branche & takene) | jumpe | jalre;
  // ---------------- EX/MEM
  reg regwritem, memwritem_r; reg [1:0] resultsrcm; reg [31:0] aluoutm_r, writedatam_r, pcplus4m; reg [4:0] rdm;
  always @(posedge clk) begin
    if (reset) begin regwritem <= 0; memwritem_r <= 0; resultsrcm <= 0; aluoutm_r <= 0; writedatam_r <= 0; pcplus4m <= 0; rdm <= 0; end
    else begin regwritem <= regwritee; memwritem_r <= memwritee; resultsrcm <= resultsrce; aluoutm_r <= aluoute;
               writedatam_r <= srcbe_f; pcplus4m <= pcplus4e; rdm <= rde; end
  end
  assign memwritem = memwritem_r; assign aluoutm = aluoutm_r; assign writedatam = writedatam_r;
  assign aluoutm_fwd = (resultsrcm == 2'd2) ? pcplus4m : aluoutm_r;     // jal/jalr: the value to forward is PC+4
  // ---------------- MEM/WB
  reg regwritew_r; reg [1:0] resultsrcw; reg [31:0] aluoutw, readdataw, pcplus4w; reg [4:0] rdw_r;
  always @(posedge clk) begin
    if (reset) begin regwritew_r <= 0; resultsrcw <= 0; aluoutw <= 0; readdataw <= 0; pcplus4w <= 0; rdw_r <= 0; end
    else begin regwritew_r <= regwritem; resultsrcw <= resultsrcm; aluoutw <= aluoutm_r; readdataw <= readdatam; pcplus4w <= pcplus4m; rdw_r <= rdm; end
  end
  assign regwritew = regwritew_r; assign rdw = rdw_r;
  assign resultw = (resultsrcw == 2'd1) ? readdataw : (resultsrcw == 2'd2) ? pcplus4w : aluoutw;
  // ---------------- hazards
  rv_hazard hz (instrd[19:15], instrd[24:20], rs1e, rs2e, rde, rdm, rdw, regwritem, regwritew, resultsrce == 2'd1, pcsrce,
                forwarda, forwardb, stallf, stalld, flushd, flushe);
endmodule
"""
