G = ("soc-map", "SoC basics: memory map and boot")

MAP1 = """<table class="mm"><tr><th>Slave</th><th>Start</th><th>End</th><th>Size</th><th>hsel bit</th></tr>
<tr><td>FLASH</td><td>0x0000_0000</td><td>0x0003_FFFF</td><td>256 KB</td><td>0</td></tr>
<tr><td>SRAM</td><td>0x2000_0000</td><td>0x2000_FFFF</td><td>64 KB</td><td>1</td></tr>
<tr><td>UART</td><td>0x4000_0000</td><td>0x4000_0FFF</td><td>4 KB</td><td>2</td></tr>
<tr><td>GPIO</td><td>0x4000_1000</td><td>0x4000_1FFF</td><td>4 KB</td><td>3</td></tr>
<tr><td colspan="4">anything else</td><td>none (hsel = 0)</td></tr></table>"""

MAP2 = """<table class="mm"><tr><th>Slave</th><th>Start</th><th>End</th><th>Size</th><th>hsel bit</th></tr>
<tr><td>FLASH</td><td>0x0000_0000</td><td>0x0003_FFFF</td><td>256 KB</td><td>0</td></tr>
<tr><td>SRAM</td><td>0x2000_0000</td><td>0x2000_FFFF</td><td>64 KB</td><td>1</td></tr>
<tr><td>UART</td><td>0x4000_0000</td><td>0x4000_0FFF</td><td>4 KB</td><td>2</td></tr>
<tr><td>GPIO</td><td>0x4000_1000</td><td>0x4000_1FFF</td><td>4 KB</td><td>3</td></tr>
<tr><td>TIMER</td><td>0x4000_2000</td><td>0x4000_2FFF</td><td>4 KB</td><td>4</td></tr>
<tr><td colspan="4">anything else: default slave (answers with an ERROR response)</td><td>5</td></tr></table>"""

LABS = [
dict(id="soc-memmap", title="Memory map detective",
 problem="Every SoC starts with a memory map: the CPU puts an address on the bus and the address decoder picks one slave. This decoder was written from the spec table below, but two regions are decoded wrong: the boot code writes its stack to SRAM and the data lands in flash.",
 tasks=["Read the memory map table and compare each region with its compare in addr_decode.", "Fix the two wrong compares. Each region is a range of upper address bits: a 4 KB region checks haddr[31:12], a 64 KB region haddr[31:16].", "Run: the testbench tries 9 addresses and prints which slave each one reaches."],
 learn="An address decoder compares the upper address bits with the region base; the region size decides how many bits are compared. Exactly one hsel bit is high for a mapped address.",
 html=MAP1,
 design="""// Address decoder for the SoC bus (see the memory map in the lab brief).
// hsel is one-hot: bit 0 FLASH, bit 1 SRAM, bit 2 UART, bit 3 GPIO. Unmapped: hsel = 0.
module addr_decode (input wire [31:0] haddr, output reg [3:0] hsel);
  always @* begin
    hsel = 4'b0000;
    if (haddr[31:18] == 14'h0000)  hsel[0] = 1'b1;   // FLASH 256 KB
    if (haddr[31:16] == 16'h0000)  hsel[1] = 1'b1;   // SRAM   64 KB
    if (haddr[31:12] == 20'h40000) hsel[2] = 1'b1;   // UART    4 KB
    if (haddr[31:12] == 20'h40010) hsel[3] = 1'b1;   // GPIO    4 KB
    // TODO: two of the four compares do not match the memory map
  end
endmodule
""",
 sol="""// Address decoder for the SoC bus (see the memory map in the lab brief).
// hsel is one-hot: bit 0 FLASH, bit 1 SRAM, bit 2 UART, bit 3 GPIO. Unmapped: hsel = 0.
module addr_decode (input wire [31:0] haddr, output reg [3:0] hsel);
  always @* begin
    hsel = 4'b0000;
    if (haddr[31:18] == 14'h0000)  hsel[0] = 1'b1;   // FLASH 256 KB
    if (haddr[31:16] == 16'h2000)  hsel[1] = 1'b1;   // SRAM   64 KB at 0x2000_0000
    if (haddr[31:12] == 20'h40000) hsel[2] = 1'b1;   // UART    4 KB
    if (haddr[31:12] == 20'h40001) hsel[3] = 1'b1;   // GPIO    4 KB at 0x4000_1000
  end
endmodule
""",
 tb="""module tb;
  reg [31:0] haddr; wire [3:0] hsel;
  reg [31:0] A [0:8]; reg [3:0] E [0:8];
  integer i, errors = 0;
  addr_decode dut (.haddr(haddr), .hsel(hsel));
  function [39:0] name(input [3:0] h);
    case (h) 4'b0001: name = "FLASH"; 4'b0010: name = "SRAM"; 4'b0100: name = "UART"; 4'b1000: name = "GPIO";
      4'b0000: name = "none"; default: name = "MANY"; endcase
  endfunction
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    A[0] = 32'h0000_0000; E[0] = 4'b0001;   A[1] = 32'h0003_FFFC; E[1] = 4'b0001;
    A[2] = 32'h0004_0000; E[2] = 4'b0000;   A[3] = 32'h2000_0000; E[3] = 4'b0010;
    A[4] = 32'h2000_FFFC; E[4] = 4'b0010;   A[5] = 32'h2001_0000; E[5] = 4'b0000;
    A[6] = 32'h4000_0004; E[6] = 4'b0100;   A[7] = 32'h4000_1008; E[7] = 4'b1000;
    A[8] = 32'h4000_2000; E[8] = 4'b0000;
    for (i = 0; i < 9; i = i + 1) begin
      haddr = A[i]; #10;
      $display("0x%h -> %0s %0s", haddr, name(hsel), hsel === E[i] ? "" : {"   <-- expected ", name(E[i])});
      if (hsel !== E[i]) errors = errors + 1;
    end
    if (errors == 0) $display("PASS: every address reaches the right slave");
    else $display("FAIL: %0d of 9 addresses decoded wrong", errors);
    $finish;
  end
endmodule
""",
 quiz=[dict(q="A region of 64 KB at 0x2000_0000: which address bits does the decoder compare?", options=["haddr[31:12]", "haddr[31:16]", "haddr[15:0]", "haddr[31:18]"], answer=1, explain="64 KB = 2^16 bytes, so the low 16 bits select a byte inside the region and the upper 16 bits select the region."),
       dict(q="What should hsel be for an address that is in no region?", options=["The last slave that was selected", "All zeros (or a default slave)", "FLASH, because it is at 0", "All ones"], answer=1, explain="No real slave may answer; real SoCs route it to a default slave that returns an error.")]),

dict(id="soc-overlap", title="Overlapping regions and the default slave",
 problem="A new TIMER was added to the peripheral space. Now a write to the UART also starts the timer: two slaves answer the same address. And a stray pointer to an unmapped address hangs the bus because nobody answers it.",
 tasks=["Fix the TIMER compare so it covers only 0x4000_2000 to 0x4000_2FFF.", "Add the default slave: hsel[5] is high for every address that is in no region.", "The testbench sweeps 3,000 addresses: exactly one hsel bit must be high every time."],
 learn="Region sizes must match the spec, and every address must reach exactly one slave. The default slave gives an ERROR response, so a bad pointer becomes a bus fault the CPU can handle instead of a hang.",
 html=MAP2,
 design="""// hsel is one-hot: 0 FLASH, 1 SRAM, 2 UART, 3 GPIO, 4 TIMER, 5 DEFAULT.
module addr_decode (input wire [31:0] haddr, output reg [5:0] hsel);
  always @* begin
    hsel = 6'b000000;
    if (haddr[31:18] == 14'h0000)  hsel[0] = 1'b1;   // FLASH 256 KB
    if (haddr[31:16] == 16'h2000)  hsel[1] = 1'b1;   // SRAM   64 KB
    if (haddr[31:12] == 20'h40000) hsel[2] = 1'b1;   // UART    4 KB
    if (haddr[31:12] == 20'h40001) hsel[3] = 1'b1;   // GPIO    4 KB
    if (haddr[31:14] == 18'h10000) hsel[4] = 1'b1;   // TIMER   (TODO: wrong size and base)
    // TODO: default slave: hsel[5] when no other bit is set
  end
endmodule
""",
 sol="""// hsel is one-hot: 0 FLASH, 1 SRAM, 2 UART, 3 GPIO, 4 TIMER, 5 DEFAULT.
module addr_decode (input wire [31:0] haddr, output reg [5:0] hsel);
  always @* begin
    hsel = 6'b000000;
    if (haddr[31:18] == 14'h0000)  hsel[0] = 1'b1;   // FLASH 256 KB
    if (haddr[31:16] == 16'h2000)  hsel[1] = 1'b1;   // SRAM   64 KB
    if (haddr[31:12] == 20'h40000) hsel[2] = 1'b1;   // UART    4 KB
    if (haddr[31:12] == 20'h40001) hsel[3] = 1'b1;   // GPIO    4 KB
    if (haddr[31:12] == 20'h40002) hsel[4] = 1'b1;   // TIMER   4 KB at 0x4000_2000
    if (hsel[4:0] == 5'b00000)     hsel[5] = 1'b1;   // default slave
  end
endmodule
""",
 tb="""module tb;
  reg [31:0] haddr; wire [5:0] hsel; reg [5:0] exp;
  integer i, bad_onehot = 0, bad = 0, shown = 0;
  addr_decode dut (.haddr(haddr), .hsel(hsel));
  function [5:0] golden(input [31:0] a);
    if (a < 32'h0004_0000) golden = 6'b000001;
    else if (a >= 32'h2000_0000 && a <= 32'h2000_FFFF) golden = 6'b000010;
    else if (a >= 32'h4000_0000 && a <= 32'h4000_0FFF) golden = 6'b000100;
    else if (a >= 32'h4000_1000 && a <= 32'h4000_1FFF) golden = 6'b001000;
    else if (a >= 32'h4000_2000 && a <= 32'h4000_2FFF) golden = 6'b010000;
    else golden = 6'b100000;
  endfunction
  task check(input [31:0] a);
    begin
      haddr = a; #1; exp = golden(a);
      if (hsel == 0 || (hsel & (hsel - 1)) != 0) bad_onehot = bad_onehot + 1;
      if (hsel !== exp) begin
        bad = bad + 1;
        if (shown < 6) begin $display("  0x%h: hsel = %b, expected %b", a, hsel, exp); shown = shown + 1; end
      end
    end
  endtask
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    check(32'h4000_0000); check(32'h4000_0FFC); check(32'h4000_1000); check(32'h4000_2000);
    check(32'h4000_2FFC); check(32'h4000_3000); check(32'h1000_0000); check(32'hFFFF_FFFC);
    for (i = 0; i < 3000; i = i + 1) begin
      case (i % 3)
        0: check({20'h40000, 12'h0} + ($random & 32'h7FFC));          // peripheral space
        1: check({$random} & 32'hFFFF_FFFC);                          // anywhere
        2: check(32'h2000_0000 + ({$random} & 32'h1_FFFC));           // around SRAM
      endcase
    end
    $display("%0d addresses with more or fewer than one slave, %0d decoded wrong", bad_onehot, bad);
    if (bad == 0 && bad_onehot == 0) $display("PASS: every address reaches exactly one slave");
    else $display("FAIL: fix the overlap and add the default slave");
    $finish;
  end
endmodule
""",
 quiz=[dict(q="The TIMER decoded haddr[31:14] == 18'h10000. Which addresses did it claim?", options=["0x4000_2000 to 0x4000_2FFF", "0x4000_0000 to 0x4000_3FFF (16 KB)", "Only 0x4000_0000", "0x1000_0000 to 0x1000_3FFF"], answer=1, explain="Comparing 18 upper bits leaves 14 low bits: a 16 KB region from 0x4000_0000, on top of UART and GPIO."),
       dict(q="What does the AHB default slave do?", options=["Nothing: it ignores the transfer", "Returns an ERROR response, so the CPU takes a bus fault", "Copies the transfer to SRAM", "Resets the bus"], answer=1, explain="The default slave makes unmapped accesses visible as a bus fault instead of hanging the bus.")]),

dict(id="soc-boot", title="Boot from reset: SP, PC and the vector table",
 problem="After reset a Cortex-M core does not start at address 0. It reads two words from the vector table: word 0 is the initial stack pointer, word 1 is the reset handler address. This boot sequencer gets three things wrong, so the CPU fetches junk.",
 tasks=["The vector table is at VTOR = 0x0000_0000 in this SoC (the ROM is mapped there).", "Word 0 (VTOR + 0) loads SP; word 1 (VTOR + 4) loads PC.", "The reset vector has bit 0 set (Thumb state). Clear it: PC must be even.", "Pass when SP = 0x2000_8000, PC = 0x0000_0100 and the first fetch returns the NOP 0xBF00BF00."],
 learn="Cortex-M reset: SP = mem[VTOR], PC = mem[VTOR + 4] with bit 0 = Thumb bit. Execution starts at the reset handler, never at the table itself.",
 html="""<table class="mm"><tr><th>ROM address</th><th>Content</th></tr>
<tr><td>0x0000_0000</td><td>0x2000_8000 &nbsp;initial SP (top of 32 KB SRAM)</td></tr>
<tr><td>0x0000_0004</td><td>0x0000_0101 &nbsp;Reset_Handler | 1 (Thumb bit)</td></tr>
<tr><td>0x0000_0008 ...</td><td>NMI, HardFault, ... vectors</td></tr>
<tr><td>0x0000_0100</td><td>0xBF00BF00 &nbsp;first instructions (NOP, NOP)</td></tr></table>""",
 design="""// Boot sequencer: what a Cortex-M core does in the first cycles after reset.
// The ROM answers in the same cycle: rdata = ROM[addr].
module boot_ctrl #(parameter [31:0] VTOR = 32'h0800_0000) (   // TODO: where is the vector table?
  input  wire        clk, rst,
  input  wire [31:0] rdata,
  output reg  [31:0] addr,
  output reg  [31:0] sp, pc,
  output reg         running);
  reg [1:0] st;
  always @(posedge clk) begin
    if (rst) begin st <= 0; addr <= VTOR; sp <= 0; pc <= 0; running <= 0; end
    else case (st)
      2'd0: begin pc <= rdata; addr <= VTOR + 4; st <= 2'd1; end   // TODO: which word is which?
      2'd1: begin sp <= rdata; st <= 2'd2; end                     // TODO: Thumb bit
      2'd2: begin addr <= pc; running <= 1'b1; st <= 2'd3; end      // first instruction fetch
      default: ;
    endcase
  end
endmodule
""",
 sol="""// Boot sequencer: what a Cortex-M core does in the first cycles after reset.
// The ROM answers in the same cycle: rdata = ROM[addr].
module boot_ctrl #(parameter [31:0] VTOR = 32'h0000_0000) (
  input  wire        clk, rst,
  input  wire [31:0] rdata,
  output reg  [31:0] addr,
  output reg  [31:0] sp, pc,
  output reg         running);
  reg [1:0] st;
  always @(posedge clk) begin
    if (rst) begin st <= 0; addr <= VTOR; sp <= 0; pc <= 0; running <= 0; end
    else case (st)
      2'd0: begin sp <= rdata; addr <= VTOR + 4; st <= 2'd1; end       // word 0: initial SP
      2'd1: begin pc <= rdata & ~32'h1; st <= 2'd2; end                // word 1: reset vector, Thumb bit cleared
      2'd2: begin addr <= pc; running <= 1'b1; st <= 2'd3; end          // first instruction fetch
      default: ;
    endcase
  end
endmodule
""",
 tb="""module tb;
  reg clk = 0, rst = 1;
  always #5 clk = ~clk;
  wire [31:0] addr, sp, pc; wire running; reg [31:0] rdata;
  boot_ctrl dut (.clk(clk), .rst(rst), .rdata(rdata), .addr(addr), .sp(sp), .pc(pc), .running(running));
  // ROM at 0x0000_0000 (1 KB). Other addresses read as 0xFFFF_FFFF (nothing there).
  always @* begin
    if (addr[31:10] != 0) rdata = 32'hFFFF_FFFF;
    else case (addr[9:2])
      8'h00: rdata = 32'h2000_8000;
      8'h01: rdata = 32'h0000_0101;
      8'h02: rdata = 32'h0000_0201;
      8'h03: rdata = 32'h0000_0301;
      8'h40: rdata = 32'hBF00_BF00;
      default: rdata = 32'h0000_0000;
    endcase
  end
  integer errors = 0;
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    repeat (2) @(negedge clk); rst = 0;
    repeat (6) @(negedge clk);
    $display("SP          = 0x%h (expected 0x20008000)", sp);
    $display("PC          = 0x%h (expected 0x00000100)", pc);
    $display("first fetch = 0x%h from 0x%h (expected 0xbf00bf00 from 0x00000100)", rdata, addr);
    if (sp !== 32'h2000_8000) errors = errors + 1;
    if (pc !== 32'h0000_0100) errors = errors + 1;
    if (!running || addr !== 32'h0000_0100 || rdata !== 32'hBF00_BF00) errors = errors + 1;
    if (errors == 0) $display("PASS: the core boots: SP and PC loaded from the vector table");
    else $display("FAIL: %0d of 3 boot checks wrong", errors);
    $finish;
  end
endmodule
""",
 quiz=[dict(q="Which word of the Cortex-M vector table holds the initial stack pointer?", options=["Word 0 (VTOR + 0)", "Word 1 (VTOR + 4)", "The last word", "None: SP starts at 0"], answer=0, explain="Word 0 is the initial MSP; word 1 is the reset vector."),
       dict(q="Why does the reset vector 0x0000_0101 have bit 0 set?", options=["It is a mistake", "It marks Thumb state; the CPU clears it and starts at 0x100", "It means the handler is in RAM", "It enables interrupts"], answer=1, explain="Cortex-M only runs Thumb code; bit 0 of a branch target must be 1 and is not part of the address.")]),
]
