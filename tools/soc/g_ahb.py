G = ("soc-ahb", "AHB-Lite, UART and interrupts")

# AHB-Lite master model for the testbenches: N transfers back to back, honouring HREADY.
# Signals change just after a rising edge; decisions use the values at the falling edge before the next one.
def ahb_master(n, init):
    return """  // ---- AHB-Lite master model (given): %d transfers, pipelined, honours HREADY ----
  reg [31:0] A [0:%d]; reg W [0:%d]; reg [31:0] D [0:%d];
  integer k, dk, cyc = 0, errors = 0, checked = 0;
  always @(posedge hclk) cyc = cyc + 1;
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
%s    hsel = 0; htrans = 0; haddr = 0; hwrite = 0; hwdata = 0;
    repeat (2) @(negedge hclk); hresetn = 1;
    k = 0; dk = -1;
    hsel = 1; htrans = 2'b10; haddr = A[0]; hwrite = W[0];
    while (k <= %d) begin
      @(negedge hclk);
      if (hready) begin
        if (dk >= 0 && !W[dk]) begin
          checked = checked + 1;
          $display("read  0x%%h -> 0x%%h %%s", A[dk], hrdata, hrdata === D[dk] ? "" : "  <-- wrong");
          if (hrdata !== D[dk]) errors = errors + 1;
        end else if (dk >= 0) $display("write 0x%%h <- 0x%%h", A[dk], D[dk]);
        dk = (k < %d) ? k : -1; k = k + 1;
        @(posedge hclk); #1;
        hwdata = (dk >= 0 && W[dk]) ? D[dk] : 32'h0;               // data phase of the accepted transfer
        if (k < %d) begin htrans = 2'b10; haddr = A[k]; hwrite = W[k]; end   // next address phase
        else begin htrans = 2'b00; hwrite = 0; end
      end
      if (cyc > 400) begin $display("FAIL: bus hung (HREADY stuck low)"); $finish; end
    end
""" % (n, n - 1, n - 1, n - 1, init, n, n, n)

AHB_PORTS = "input wire hclk, hresetn, hsel, input wire [31:0] haddr, input wire [1:0] htrans, input wire hwrite, input wire hready, input wire [31:0] hwdata, output wire [31:0] hrdata, output wire hreadyout, output wire hresp"
AHB_TBSIG = """  reg hclk = 0, hresetn = 0;
  always #5 hclk = ~hclk;
  reg hsel; reg [31:0] haddr; reg [1:0] htrans; reg hwrite; reg [31:0] hwdata;
  wire [31:0] hrdata; wire hreadyout, hresp; wire hready = hreadyout;   // single slave: HREADY = HREADYOUT
"""

SRAM_HEAD = """// AHB-Lite SRAM slave (1 KB). Zero wait states.
// AHB is pipelined: the address phase of transfer N overlaps the data phase of transfer N-1.
// HWDATA for a write arrives one cycle AFTER its address.
module ahb_sram (""" + AHB_PORTS + """);
  reg [31:0] mem [0:255];
  reg [7:0] a_addr; reg a_write, a_valid;
  assign hreadyout = 1'b1;
  assign hresp = 1'b0;
  // Address phase: remember the transfer
  always @(posedge hclk or negedge hresetn)
    if (!hresetn) begin a_valid <= 1'b0; a_write <= 1'b0; a_addr <= 8'd0; end
    else if (hready) begin a_valid <= hsel && htrans[1]; a_write <= hwrite; a_addr <= haddr[9:2]; end
"""

WAIT_HEAD = """// AHB-Lite slave for a slow peripheral. Its registers sit behind 2 pipeline stages:
// the value for the address in raddr appears on rdata 2 clocks later (given, do not change).
module slow_periph (""" + AHB_PORTS + """);
  reg [7:0] raddr; reg [31:0] s1, rdata;
  always @(posedge hclk) begin s1 <= 32'hCAFE_0000 | raddr; rdata <= s1; end
  assign hrdata = rdata;
  assign hresp = 1'b0;
"""

LABS = [
dict(id="soc-ahb-phase", title="AHB pipeline: address phase vs data phase",
 problem="AHB-Lite is pipelined: while transfer N is in its address phase, transfer N-1 is in its data phase. HWDATA for a write comes one clock after its address. This SRAM slave writes in the address phase, so every word lands with the wrong data.",
 tasks=["The address-phase register (a_addr, a_write, a_valid) is already there.", "Write mem in the data phase: use the registered address and the HWDATA of this cycle.", "The master writes 4 words back to back, then reads them back."],
 learn="AHB address and control are registered in the address phase and used in the data phase. A slave that writes with the current HADDR uses the data of the previous transfer.",
 design=SRAM_HEAD + """  // TODO: this writes in the address phase, with the HWDATA of the previous transfer
  always @(posedge hclk)
    if (hsel && htrans[1] && hwrite && hready) mem[haddr[9:2]] <= hwdata;
  // Data phase read (correct)
  assign hrdata = mem[a_addr];
endmodule
""",
 sol=SRAM_HEAD + """  // Data phase write: registered address, this cycle's HWDATA
  always @(posedge hclk)
    if (a_valid && a_write && hready) mem[a_addr] <= hwdata;
  // Data phase read
  assign hrdata = mem[a_addr];
endmodule
""",
 tb="module tb;\n" + AHB_TBSIG + """  ahb_sram dut (.hclk(hclk), .hresetn(hresetn), .hsel(hsel), .haddr(haddr), .htrans(htrans), .hwrite(hwrite),
    .hready(hready), .hwdata(hwdata), .hrdata(hrdata), .hreadyout(hreadyout), .hresp(hresp));
""" + ahb_master(8, """    A[0] = 32'h10; W[0] = 1; D[0] = 32'hA1A1_0001;  A[1] = 32'h14; W[1] = 1; D[1] = 32'hB2B2_0002;
    A[2] = 32'h18; W[2] = 1; D[2] = 32'hC3C3_0003;  A[3] = 32'h1C; W[3] = 1; D[3] = 32'hD4D4_0004;
    A[4] = 32'h10; W[4] = 0; D[4] = 32'hA1A1_0001;  A[5] = 32'h14; W[5] = 0; D[5] = 32'hB2B2_0002;
    A[6] = 32'h18; W[6] = 0; D[6] = 32'hC3C3_0003;  A[7] = 32'h1C; W[7] = 0; D[7] = 32'hD4D4_0004;
""") + """    if (errors == 0 && checked == 4) $display("PASS: 4 pipelined writes and 4 reads are correct");
    else $display("FAIL: %0d of 4 reads returned the wrong word", errors);
    $finish;
  end
endmodule
""",
 quiz=[dict(q="In AHB-Lite, when does HWDATA for a write appear on the bus?", options=["With HADDR, in the address phase", "One cycle later, in the data phase", "Two cycles later", "Only when HRESP is OKAY"], answer=1, explain="Address and control lead; write data follows in the data phase."),
       dict(q="Back-to-back transfers: which transfer's address is on HADDR while HWDATA carries the data of transfer N?", options=["Transfer N", "Transfer N+1", "Transfer N-1", "No address: the bus is idle"], answer=1, explain="The pipeline overlaps the data phase of N with the address phase of N+1.")]),

dict(id="soc-ahb-wait", title="HREADY wait states for a slow peripheral",
 problem="This peripheral needs 2 extra clocks to return read data. The slave never stretches the data phase (HREADYOUT is always 1), so the master samples HRDATA too early and gets the previous value.",
 tasks=["Keep HREADYOUT low for exactly 2 cycles of each read's data phase, then drive it high with the data.", "Capture the address in the address phase (only when HREADY is high).", "The master does 6 back-to-back reads and waits whenever HREADY is low."],
 learn="A slave inserts wait states by driving HREADYOUT low in the data phase. While HREADY is low the master holds the next address phase, so the pipeline simply stretches.",
 design=WAIT_HEAD + """  // TODO: no wait states: the data is not ready yet when the master samples it
  assign hreadyout = 1'b1;
  always @(posedge hclk)
    if (hready && hsel && htrans[1]) raddr <= haddr[7:0];
endmodule
""",
 sol=WAIT_HEAD + """  reg busy; reg [1:0] cnt;
  always @(posedge hclk or negedge hresetn)
    if (!hresetn) begin busy <= 1'b0; cnt <= 2'd0; raddr <= 8'd0; end
    else if (hready) begin                       // a data phase ends now (or the bus was idle)
      if (hsel && htrans[1]) begin raddr <= haddr[7:0]; busy <= 1'b1; cnt <= 2'd0; end
      else busy <= 1'b0;
    end
    else if (busy) cnt <= cnt + 2'd1;           // waiting for the pipeline
  assign hreadyout = !busy || cnt == 2'd2;      // 2 wait states, then the data
endmodule
""",
 tb="module tb;\n" + AHB_TBSIG + """  slow_periph dut (.hclk(hclk), .hresetn(hresetn), .hsel(hsel), .haddr(haddr), .htrans(htrans), .hwrite(hwrite),
    .hready(hready), .hwdata(hwdata), .hrdata(hrdata), .hreadyout(hreadyout), .hresp(hresp));
""" + ahb_master(6, """    for (k = 0; k < 6; k = k + 1) begin A[k] = 32'h4000_0004 * (k + 1); W[k] = 0; D[k] = 32'hCAFE_0000 | (8'h04 * (k + 1)); end
""") + """    $display("6 reads took %0d cycles (6 x 3 = 18 with 2 wait states each)", cyc - 3);
    if (errors == 0 && checked == 6) $display("PASS: every read returns its own data");
    else $display("FAIL: %0d of 6 reads returned the wrong data", errors);
    $finish;
  end
endmodule
""",
 quiz=[dict(q="Who drives HREADY low to insert a wait state?", options=["The master", "The selected slave (through HREADYOUT and the bus mux)", "The arbiter", "The clock controller"], answer=1, explain="The slave in its data phase stretches the transfer; the interconnect feeds its HREADYOUT back as HREADY to everyone."),
       dict(q="While HREADY is low, what must the master do with the next address phase?", options=["Change it to IDLE", "Hold it unchanged", "Repeat the previous address", "Nothing: it is already accepted"], answer=1, explain="An address phase is only accepted on a clock edge where HREADY is high.")]),

dict(id="soc-uart-baud", title="UART baud divider: 115200 at 50 MHz",
 problem="The SoC UART should send at 115200 baud from a 50 MHz clock. The divider is wrong, so the terminal shows garbage instead of HELLO.",
 tasks=["DIV is the number of clocks per bit. Compute it from CLK_HZ and BAUD (round to the nearest integer).", "The testbench is a UART receiver at exactly 115200 baud: it measures your bit time and decodes the characters.", "Pass when it reads HELLO and the bit time is within 2% of 8,681 ns."],
 learn="DIV = round(CLK_HZ / BAUD) = round(50,000,000 / 115,200) = 434. The receiver samples mid-bit, so about 4% total error over a 10-bit frame is the limit; 434 gives 0.01%.",
 design="""`timescale 1ns/1ps
// UART transmitter: 8N1 (start bit, 8 data bits LSB first, stop bit).
module uart_tx #(parameter CLK_HZ = 50_000_000, parameter BAUD = 115_200) (
  input  wire       clk, rst,
  input  wire [7:0] data,
  input  wire       start,
  output reg        tx,
  output wire       busy);
  localparam DIV = 500;   // TODO: clocks per bit for BAUD at CLK_HZ
  reg [9:0] shreg; reg [3:0] nbits; reg [15:0] cnt;
  assign busy = (nbits != 0);
  always @(posedge clk) begin
    if (rst) begin tx <= 1'b1; nbits <= 0; cnt <= 0; end
    else if (!busy) begin
      if (start) begin shreg <= {1'b1, data, 1'b0}; nbits <= 10; cnt <= 0; end
    end else begin
      tx <= shreg[0];
      if (cnt == DIV - 1) begin cnt <= 0; shreg <= {1'b1, shreg[9:1]}; nbits <= nbits - 1; end
      else cnt <= cnt + 1;
    end
  end
endmodule
""",
 sol="""`timescale 1ns/1ps
// UART transmitter: 8N1 (start bit, 8 data bits LSB first, stop bit).
module uart_tx #(parameter CLK_HZ = 50_000_000, parameter BAUD = 115_200) (
  input  wire       clk, rst,
  input  wire [7:0] data,
  input  wire       start,
  output reg        tx,
  output wire       busy);
  localparam DIV = (CLK_HZ + BAUD / 2) / BAUD;   // = 434
  reg [9:0] shreg; reg [3:0] nbits; reg [15:0] cnt;
  assign busy = (nbits != 0);
  always @(posedge clk) begin
    if (rst) begin tx <= 1'b1; nbits <= 0; cnt <= 0; end
    else if (!busy) begin
      if (start) begin shreg <= {1'b1, data, 1'b0}; nbits <= 10; cnt <= 0; end
    end else begin
      tx <= shreg[0];
      if (cnt == DIV - 1) begin cnt <= 0; shreg <= {1'b1, shreg[9:1]}; nbits <= nbits - 1; end
      else cnt <= cnt + 1;
    end
  end
endmodule
""",
 tb="""`timescale 1ns/1ps
module tb;
  reg clk = 0, rst = 1;
  always #10 clk = ~clk;                   // 50 MHz
  reg [7:0] data; reg start = 0; wire tx, busy;
  uart_tx dut (.clk(clk), .rst(rst), .data(data), .start(start), .tx(tx), .busy(busy));
  localparam real BIT = 1.0e9 / 115200.0;  // 8680.6 ns
  reg [8*5:1] msg = "HELLO"; reg [8*8:1] got = 0; integer n = 0, i, j, ferr = 0; reg [7:0] c;
  real t0, tlast = -1, tbit = 1.0e9;
  // Bit time = the shortest time between two edges on tx
  always @(tx) if (!rst) begin
    if (tlast >= 0 && $realtime - tlast < tbit) tbit = $realtime - tlast;
    tlast = $realtime;
  end
  // Receiver at exactly 115200 baud
  initial begin
    forever begin
      @(negedge tx); t0 = $realtime;
      #(1.5 * BIT);
      for (j = 0; j < 8; j = j + 1) begin c[j] = tx; #(BIT); end
      if (tx !== 1'b1) ferr = ferr + 1;      // stop bit
      got = {got[8*7:1], c}; n = n + 1;
      $display("RX char %0d: 0x%h '%c'", n, c, (c >= 32 && c < 127) ? c : 8'h3F);
    end
  end
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    repeat (3) @(negedge clk); rst = 0;
    for (i = 5; i >= 1; i = i - 1) begin
      data = msg[8*i -: 8]; start = 1; @(negedge clk); start = 0;
      @(negedge clk); while (busy) @(negedge clk);
      repeat (20) @(negedge clk);
    end
    #(3 * BIT);
    $display("bit time %0.1f ns (115200 baud = %0.1f ns)", tbit, BIT);
    if (n == 5 && got[8*5:1] == "HELLO" && ferr == 0 && tbit > 0.98 * BIT && tbit < 1.02 * BIT)
      $display("PASS: the terminal reads HELLO at 115200 baud");
    else $display("FAIL: the terminal got %0d characters, framing errors %0d", n, ferr);
    $finish;
  end
endmodule
""",
 quiz=[dict(q="Clocks per bit for 115200 baud at 50 MHz?", options=["115", "434", "500", "4340"], answer=1, explain="50,000,000 / 115,200 = 434.03."),
       dict(q="Why does the receiver sample in the middle of each bit?", options=["It is faster", "It leaves the most margin for clock mismatch on both sides of the bit", "The start bit is longer", "To skip the stop bit"], answer=1, explain="Mid-bit sampling tolerates drift in either direction until the error reaches half a bit at the end of the frame.")]),

dict(id="soc-nvic-prio", title="NVIC priority: who gets served first?",
 problem="Four interrupts can be pending at the same time. Like the Arm NVIC, a lower priority number means more urgent, and on a tie the lower IRQ number wins. This selector just serves the lowest IRQ number and ignores the priorities.",
 tasks=["prio[2i+1:2i] is the 2-bit priority of IRQ i (0 is the most urgent).", "Output the pending IRQ with the lowest priority value; on a tie, the lowest IRQ number.", "The testbench checks all 4,096 combinations of pending bits and priorities."],
 learn="The NVIC picks the highest-priority pending interrupt (lowest number). With IRQ0 = 3, IRQ1 = 1, IRQ2 = 0, IRQ3 = 1 all pending, the order is IRQ2, IRQ1, IRQ3, IRQ0; consecutive handlers are tail-chained without a full return.",
 design="""// Interrupt selector: which pending interrupt does the CPU take next?
module irq_select (
  input  wire [3:0] pend,       // pending IRQs
  input  wire [7:0] prio,       // prio[2i+1:2i] = priority of IRQ i, 0 = most urgent
  output reg        valid,
  output reg  [1:0] id);
  integer i;
  always @* begin
    valid = 1'b0; id = 2'd0;
    // TODO: serves the lowest IRQ number and ignores prio
    for (i = 3; i >= 0; i = i - 1)
      if (pend[i]) begin valid = 1'b1; id = i; end
  end
endmodule
""",
 sol="""// Interrupt selector: which pending interrupt does the CPU take next?
module irq_select (
  input  wire [3:0] pend,       // pending IRQs
  input  wire [7:0] prio,       // prio[2i+1:2i] = priority of IRQ i, 0 = most urgent
  output reg        valid,
  output reg  [1:0] id);
  integer i; reg [1:0] best;
  always @* begin
    valid = 1'b0; id = 2'd0; best = 2'd3;
    for (i = 0; i < 4; i = i + 1)
      if (pend[i] && (!valid || prio[2*i +: 2] < best)) begin   // strictly better: ties keep the lower IRQ
        valid = 1'b1; id = i; best = prio[2*i +: 2];
      end
  end
endmodule
""",
 tb="""module tb;
  reg [3:0] pend; reg [7:0] prio; wire valid; wire [1:0] id;
  integer p, q, i, errors = 0, ev, ei, eb; reg [3:0] left;
  irq_select dut (.pend(pend), .prio(prio), .valid(valid), .id(id));
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    for (p = 0; p < 16; p = p + 1)
      for (q = 0; q < 256; q = q + 1) begin
        pend = p; prio = q; #1;
        ev = 0; ei = 0; eb = 4;
        for (i = 0; i < 4; i = i + 1) if (pend[i] && ((prio >> (2 * i)) & 3) < eb) begin ev = 1; ei = i; eb = (prio >> (2 * i)) & 3; end
        if (valid !== ev[0] || (ev && id !== ei[1:0])) begin
          if (errors < 5) $display("  pend=%b prio(IRQ3..0)=%0d,%0d,%0d,%0d: got IRQ%0d, expected IRQ%0d", pend, prio[7:6], prio[5:4], prio[3:2], prio[1:0], id, ei);
          errors = errors + 1;
        end
      end
    // The example from the brief: serve, clear, repeat
    $write("Service order with IRQ0=3 IRQ1=1 IRQ2=0 IRQ3=1:");
    prio = {2'd1, 2'd0, 2'd1, 2'd3}; left = 4'b1111;
    while (left != 0) begin pend = left; #1; $write(" IRQ%0d", id); left[id] = 1'b0; end
    $display("");
    if (errors == 0) $display("PASS: the selector follows the NVIC priority rules in all 4096 cases");
    else $display("FAIL: %0d of 4096 cases served the wrong interrupt", errors);
    $finish;
  end
endmodule
""",
 quiz=[dict(q="In the Arm NVIC, which is more urgent: priority 0 or priority 3?", options=["0", "3", "They are equal", "It depends on the IRQ number"], answer=0, explain="Lower numbers are higher priority on Arm cores."),
       dict(q="Two IRQs have the same priority and are both pending. Which runs first?", options=["The higher IRQ number", "The lower IRQ number", "The one that became pending last", "Neither: they run together"], answer=1, explain="On a tie the NVIC takes the lower exception number.")]),

dict(id="soc-irq-pending", title="The lost interrupt: pending bits",
 problem="The UART raises a 1-cycle pulse when a byte arrives. The CPU only takes interrupts when it is not inside a critical section, and this interrupt input does not remember anything: a pulse during a critical section is simply lost.",
 tasks=["Make pending sticky: a pulse sets it, and it stays set until the CPU acknowledges (ack).", "If a new pulse arrives in the same cycle as ack, keep pending set (the new event must not be lost).", "Three pulses arrive, two of them while the CPU has interrupts masked: the handler must run exactly 3 times."],
 learn="Interrupt controllers latch edge or pulse events in a pending bit. The CPU clears it on entry to the handler, so an event during a masked window is served later instead of lost, and a served event never runs twice.",
 design="""// Pending bit for one interrupt line (like one bit of NVIC ISPR).
module irq_pending (
  input  wire clk, rst,
  input  wire irq_pulse,     // 1-cycle event from the peripheral
  input  wire ack,           // CPU takes the interrupt (1 cycle)
  output reg  pending);
  // TODO: pending only follows the pulse, so an event that the CPU cannot take right now is lost
  always @(posedge clk)
    if (rst) pending <= 1'b0;
    else     pending <= irq_pulse;
endmodule
""",
 sol="""// Pending bit for one interrupt line (like one bit of NVIC ISPR).
module irq_pending (
  input  wire clk, rst,
  input  wire irq_pulse,     // 1-cycle event from the peripheral
  input  wire ack,           // CPU takes the interrupt (1 cycle)
  output reg  pending);
  always @(posedge clk)
    if (rst)            pending <= 1'b0;
    else if (irq_pulse) pending <= 1'b1;   // set wins: a new event is never lost
    else if (ack)       pending <= 1'b0;
endmodule
""",
 tb="""module tb;
  reg clk = 0, rst = 1;
  always #5 clk = ~clk;
  reg irq_pulse = 0, masked = 0, ack = 0; wire pending;
  integer cyc = 0, isr = 0, busy = 0;
  irq_pending dut (.clk(clk), .rst(rst), .irq_pulse(irq_pulse), .ack(ack), .pending(pending));
  // CPU model: takes the interrupt when it is not masked and not already in the handler (6 cycles)
  always @(posedge clk) if (!rst) begin
    cyc <= cyc + 1; ack <= 1'b0;
    if (busy > 0) busy <= busy - 1;
    else if (pending && !masked && !ack) begin ack <= 1'b1; busy <= 6; isr = isr + 1; $display("cycle %0d: handler runs (%0d)", cyc, isr); end
  end
  task pulse; begin irq_pulse = 1; @(negedge clk); irq_pulse = 0; end endtask
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    repeat (2) @(negedge clk); rst = 0;
    masked = 1; repeat (5) @(negedge clk); $display("pulse 1 (interrupts masked)"); pulse; repeat (15) @(negedge clk); masked = 0;
    repeat (20) @(negedge clk);
    masked = 1; repeat (5) @(negedge clk); $display("pulse 2 (interrupts masked)"); pulse; repeat (15) @(negedge clk); masked = 0;
    repeat (20) @(negedge clk);
    $display("pulse 3 (interrupts enabled)"); pulse;
    repeat (40) @(negedge clk);
    $display("handler ran %0d times for 3 events", isr);
    if (isr == 3) $display("PASS: no interrupt lost and none served twice");
    else if (isr < 3) $display("FAIL: %0d interrupt(s) lost", 3 - isr);
    else $display("FAIL: the handler ran %0d extra times: clear pending on ack", isr - 3);
    $finish;
  end
endmodule
""",
 quiz=[dict(q="Why does an interrupt controller latch a pending bit?", options=["To make the interrupt faster", "So an event that cannot be served now is served later", "To count interrupts", "To reset the peripheral"], answer=1, explain="The CPU may be masked or busy; the pending bit remembers the event."),
       dict(q="A new pulse arrives in the same cycle as ack. What should pending be next cycle?", options=["0", "1", "X", "Whatever it was before"], answer=1, explain="The ack clears the old event; the new one must stay pending or it is lost.")]),
]
