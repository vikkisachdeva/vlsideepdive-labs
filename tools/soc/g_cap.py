G = ("soc-cap", "Capstone: mini-SoC bring-up")

CPU = """// ============================================================================
// Mini-SoC. Memory map:
//   SRAM   0x2000_0000  1 KB
//   UART   0x4000_0000  +0 TXDATA (write a character)
//   TIMER  0x4000_1000  +0 LOAD, +4 CTRL (bit0 enable, bit1 irq enable), +8 STATUS (bit0 pending, write 1 to clear)
//   anything else: default slave (reads 0xDEAD_BEEF)
// Bus: req/we/addr/wdata from the CPU; the selected slave answers with ready (1 cycle) and rdata.
// ============================================================================

// ---- CPU (given, correct): runs the firmware in its ROM -----------------------
module cpu (input wire clk, rst, output reg req, we, output reg [31:0] addr, wdata,
            input wire [31:0] rdata, input wire ready, input wire irq, output reg halted, output reg fail);
  localparam [2:0] WR = 0, RD = 1, WFI = 2, CHK0 = 3, PRINT = 4, HALT = 5;
  reg [3:0] pc; reg [2:0] op; reg [31:0] a, d;
  always @* case (pc)          // firmware
    4'd0:  {op, a, d} = {WR,  32'h2000_0010, 32'h1234_5678};   // SRAM test
    4'd1:  {op, a, d} = {WR,  32'h2000_0014, 32'hA5A5_0F0F};
    4'd2:  {op, a, d} = {RD,  32'h2000_0010, 32'h1234_5678};
    4'd3:  {op, a, d} = {RD,  32'h2000_0014, 32'hA5A5_0F0F};
    4'd4:  {op, a, d} = {WR,  32'h4000_1000, 32'd20};          // timer: 20 cycles
    4'd5:  {op, a, d} = {WR,  32'h4000_1004, 32'd3};           // enable + irq enable
    4'd6:  {op, a, d} = {WFI, 32'h0, 32'h0};                   // wait for the timer interrupt
    4'd7:  {op, a, d} = {WR,  32'h4000_1008, 32'd1};           // clear the pending interrupt
    4'd8:  {op, a, d} = {CHK0, 32'h0, 32'h0};                  // irq must be low now
    4'd9:  {op, a, d} = {WR,  32'h4000_1004, 32'd0};           // stop the timer
    4'd10: {op, a, d} = {PRINT, 32'h4000_0000, 32'h0};         // print PASS or FAIL
    default: {op, a, d} = {HALT, 32'h0, 32'h0};
  endcase
  reg [1:0] st; reg [8:0] wcnt; reg [2:0] ci;
  wire [31:0] msg = fail ? "FAIL" : "PASS";
  always @(posedge clk)
    if (rst) begin pc <= 0; st <= 0; req <= 0; we <= 0; halted <= 0; fail <= 0; wcnt <= 0; ci <= 0; end
    else case (st)
      2'd0: case (op)                                   // execute
        WR, RD: begin req <= 1; we <= (op == WR); addr <= a; wdata <= d; st <= 2'd1; end
        WFI:  if (irq) begin pc <= pc + 1; wcnt <= 0; end
              else if (wcnt == 300) begin fail <= 1; pc <= pc + 1; end
              else wcnt <= wcnt + 1;
        CHK0: begin if (irq) fail <= 1; pc <= pc + 1; end
        PRINT: if (ci == 4) pc <= pc + 1;
               else begin req <= 1; we <= 1; addr <= a; wdata <= msg[31 - 8 * ci -: 8]; st <= 2'd2; end
        default: halted <= 1;
      endcase
      2'd1: if (ready) begin                            // load/store waits for ready
              req <= 0; if (!we && rdata !== d) fail <= 1; pc <= pc + 1; st <= 2'd0;
            end
      2'd2: if (ready) begin req <= 0; ci <= ci + 1; st <= 2'd0; end
      default: st <= 2'd0;
    endcase
endmodule

// ---- UART (given): each write to TXDATA sends one character -------------------
module uart (input wire clk, rst, sel, req, we, input wire [31:0] wdata, output reg ready, output reg tx_fire, output reg [7:0] tx_char);
  always @(posedge clk)
    if (rst) begin ready <= 0; tx_fire <= 0; end
    else begin
      ready <= sel && req && !ready;
      tx_fire <= sel && req && !ready && we; tx_char <= wdata[7:0];
    end
endmodule
"""

BUGGY = """
// ---- Address decoder ------------------------------------------------------------
module bus_decode (input wire [31:0] addr, output wire s_sram, s_uart, s_tmr, s_def);
  assign s_sram = (addr[31:16] == 16'h2000);
  assign s_uart = (addr[31:12] == 20'h40001);
  assign s_tmr  = (addr[31:12] == 20'h40000);
  assign s_def  = !(s_sram || s_uart || s_tmr);
endmodule

// ---- SRAM (1 KB, 256 words) -----------------------------------------------------
module sram (input wire clk, rst, sel, req, we, input wire [9:0] off, input wire [31:0] wdata, output reg [31:0] rdata, output reg ready);
  reg [31:0] mem [0:255];
  always @(posedge clk)
    if (rst) ready <= 0;
    else begin
      ready <= sel && req && !ready;
      if (sel && req && !ready) begin
        if (we) mem[off[7:0]] <= wdata;
        else    rdata <= mem[off[9:2]];
      end
    end
endmodule

// ---- Timer with interrupt ------------------------------------------------------
module timer (input wire clk, rst, sel, req, we, input wire [3:0] off, input wire [31:0] wdata, output reg [31:0] rdata, output reg ready, output wire irq);
  reg [31:0] load, cnt; reg en, ie, pend;
  assign irq = pend && ie;
  always @(posedge clk)
    if (rst) begin ready <= 0; load <= 0; cnt <= 0; en <= 0; ie <= 0; pend <= 0; end
    else begin
      ready <= sel && req && !ready;
      if (en) begin if (cnt == 0) begin pend <= 1; cnt <= load; end else cnt <= cnt - 1; end
      if (sel && req && !ready) begin
        if (we) case (off)
          4'h0: begin load <= wdata; cnt <= wdata; end
          4'h4: {ie, en} <= wdata[1:0];
          4'h8: ;                                   // STATUS
          default: ;
        endcase
        else rdata <= (off == 4'h8) ? {31'd0, pend} : (off == 4'h4) ? {30'd0, ie, en} : load;
      end
    end
endmodule
"""

FIXED = """
// ---- Address decoder ------------------------------------------------------------
module bus_decode (input wire [31:0] addr, output wire s_sram, s_uart, s_tmr, s_def);
  assign s_sram = (addr[31:16] == 16'h2000);
  assign s_uart = (addr[31:12] == 20'h40000);      // UART at 0x4000_0000
  assign s_tmr  = (addr[31:12] == 20'h40001);      // TIMER at 0x4000_1000
  assign s_def  = !(s_sram || s_uart || s_tmr);
endmodule

// ---- SRAM (1 KB, 256 words) -----------------------------------------------------
module sram (input wire clk, rst, sel, req, we, input wire [9:0] off, input wire [31:0] wdata, output reg [31:0] rdata, output reg ready);
  reg [31:0] mem [0:255];
  always @(posedge clk)
    if (rst) ready <= 0;
    else begin
      ready <= sel && req && !ready;
      if (sel && req && !ready) begin
        if (we) mem[off[9:2]] <= wdata;             // word index for writes too
        else    rdata <= mem[off[9:2]];
      end
    end
endmodule

// ---- Timer with interrupt ------------------------------------------------------
module timer (input wire clk, rst, sel, req, we, input wire [3:0] off, input wire [31:0] wdata, output reg [31:0] rdata, output reg ready, output wire irq);
  reg [31:0] load, cnt; reg en, ie, pend;
  assign irq = pend && ie;
  always @(posedge clk)
    if (rst) begin ready <= 0; load <= 0; cnt <= 0; en <= 0; ie <= 0; pend <= 0; end
    else begin
      ready <= sel && req && !ready;
      if (en) begin if (cnt == 0) begin pend <= 1; cnt <= load; end else cnt <= cnt - 1; end
      if (sel && req && !ready) begin
        if (we) case (off)
          4'h0: begin load <= wdata; cnt <= wdata; end
          4'h4: {ie, en} <= wdata[1:0];
          4'h8: if (wdata[0]) pend <= 0;           // STATUS: write 1 to clear
          default: ;
        endcase
        else rdata <= (off == 4'h8) ? {31'd0, pend} : (off == 4'h4) ? {30'd0, ie, en} : load;
      end
    end
endmodule
"""

TOP = """
// ---- SoC top (given) ------------------------------------------------------------
module soc_top (input wire clk, rst, output wire tx_fire, output wire [7:0] tx_char, output wire halted, output wire fail);
  wire req, we, irq, ready; wire [31:0] addr, wdata, rdata;
  wire s_sram, s_uart, s_tmr, s_def;
  wire r_sram, r_uart, r_tmr; reg r_def; wire [31:0] d_sram, d_tmr;
  cpu        u_cpu (.clk(clk), .rst(rst), .req(req), .we(we), .addr(addr), .wdata(wdata), .rdata(rdata), .ready(ready), .irq(irq), .halted(halted), .fail(fail));
  bus_decode u_dec (.addr(addr), .s_sram(s_sram), .s_uart(s_uart), .s_tmr(s_tmr), .s_def(s_def));
  sram       u_ram (.clk(clk), .rst(rst), .sel(s_sram), .req(req), .we(we), .off(addr[9:0]), .wdata(wdata), .rdata(d_sram), .ready(r_sram));
  uart       u_uart(.clk(clk), .rst(rst), .sel(s_uart), .req(req), .we(we), .wdata(wdata), .ready(r_uart), .tx_fire(tx_fire), .tx_char(tx_char));
  timer      u_tmr (.clk(clk), .rst(rst), .sel(s_tmr), .req(req), .we(we), .off(addr[3:0]), .wdata(wdata), .rdata(d_tmr), .ready(r_tmr), .irq(irq));
  always @(posedge clk) r_def <= !rst && s_def && req && !r_def;          // default slave
  assign ready = r_sram | r_uart | r_tmr | r_def;
  assign rdata = s_sram ? d_sram : s_tmr ? d_tmr : 32'hDEAD_BEEF;
endmodule
"""

LABS = [
dict(id="soc-mini", title="Mini-SoC bring-up: make the firmware print PASS",
 problem="A small SoC: a CPU running firmware from ROM, an address decoder, SRAM, a UART and a timer with an interrupt. The firmware tests SRAM, starts the timer, waits for its interrupt, clears it, and prints PASS on the UART if everything worked. Three hardware blocks have one bug each. Bring the chip up.",
 tasks=["The CPU, the UART and soc_top are correct. The bugs are in bus_decode, sram and timer, one in each.", "Check each block against the memory map at the top of the design.", "Use the waveform: follow u_cpu.pc, addr, the select lines and irq.", "Pass when the UART prints PASS."],
 learn="SoC bring-up is mostly bus debug: is the address decoded to the right slave, does the slave use the right address bits, and do interrupt status bits really clear when software writes them?",
 design=CPU + BUGGY + TOP, sol=CPU + FIXED + TOP,
 tb="""module tb;
  reg clk = 0, rst = 1;
  always #5 clk = ~clk;
  wire tx_fire, halted, fail; wire [7:0] tx_char;
  reg [8*16:1] out = 0; integer n = 0, cyc = 0;
  soc_top dut (.clk(clk), .rst(rst), .tx_fire(tx_fire), .tx_char(tx_char), .halted(halted), .fail(fail));
  always @(posedge clk) begin
    cyc = cyc + 1;
    if (tx_fire) begin
      out = {out[8*15:1], tx_char}; n = n + 1;
      $display("UART: '%c' (0x%h)", (tx_char >= 32 && tx_char < 127) ? tx_char : 8'h3F, tx_char);
    end
  end
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    repeat (3) @(negedge clk); rst = 0;
    while (!halted && cyc < 3000) @(negedge clk);
    repeat (3) @(negedge clk);
    $display("firmware %0s after %0d cycles, the UART printed %0d characters", halted ? "halted" : "did not finish", cyc, n);
    if (n == 4 && out[8*4:1] == "PASS") $display("PASS: the firmware printed PASS over the UART: the SoC is up");
    else if (n == 0) $display("FAIL: nothing on the UART");
    else $display("FAIL: the UART did not print PASS");
    $finish;
  end
endmodule
""",
 quiz=[dict(q="The SRAM wrote with off[7:0] and read with off[9:2]. What happens to a write to 0x2000_0010?", options=["It works", "It lands in word 16, but the read looks in word 4", "It writes the UART", "It is ignored"], answer=1, explain="Byte offset 0x10 is word 4; using the byte offset as a word index writes word 16."),
       dict(q="Why must an interrupt status bit be cleared by software?", options=["To save power", "Otherwise the interrupt stays asserted and the handler runs again as soon as it returns", "It clears itself", "To reset the timer"], answer=1, explain="A level interrupt that is never cleared retriggers forever.")]),
]
