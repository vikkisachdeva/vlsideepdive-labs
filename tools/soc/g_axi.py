G = ("soc-axi", "AXI: handshake to interconnect")

CLK = """  reg clk = 0, rst = 1;
  always #5 clk = ~clk;
  integer cyc = 0;
  always @(posedge clk) cyc = cyc + 1;
"""

LABS = [
dict(id="soc-axi-deadlock", title="VALID/READY deadlock",
 problem="Every AXI channel uses the same handshake: a transfer happens on a clock edge where VALID and READY are both high. The spec allows a receiver to wait for VALID before it raises READY, but forbids a sender from waiting for READY before it raises VALID. This manager breaks that rule, and with a subordinate that waits for VALID nothing ever moves.",
 tasks=["The subordinate is given and legal: it raises READY only after it sees VALID.", "Fix the manager: raise VALID as soon as it has data, without looking at READY.", "Once VALID is high, keep it and the data stable until the handshake.", "Pass when all 8 beats (0 to 7) arrive in order within 100 cycles."],
 learn="AXI rule: a source must not wait for READY to assert VALID. A destination may wait for VALID before asserting READY. If both waited for each other the bus would deadlock.",
 design="""// Given: a legal AXI subordinate that waits for VALID before it raises READY.
module axi_sub (input wire clk, rst, input wire valid, input wire [7:0] data, output reg ready);
  always @(posedge clk)
    if (rst) ready <= 1'b0;
    else     ready <= valid && !ready;      // READY one cycle after it sees VALID
endmodule

// Manager: sends the 8 beats 0..7.
module axi_mgr (input wire clk, rst, input wire ready, output reg valid, output reg [7:0] data, output reg done);
  reg [3:0] n;
  always @(posedge clk)
    if (rst) begin valid <= 1'b0; data <= 8'd0; n <= 4'd0; done <= 1'b0; end
    else if (!done) begin
      if (ready && !valid) valid <= 1'b1;     // TODO: waits for READY before VALID
      if (valid && ready) begin
        data <= data + 8'd1; n <= n + 4'd1;
        if (n == 4'd7) begin valid <= 1'b0; done <= 1'b1; end
      end
    end
endmodule
""",
 sol="""// Given: a legal AXI subordinate that waits for VALID before it raises READY.
module axi_sub (input wire clk, rst, input wire valid, input wire [7:0] data, output reg ready);
  always @(posedge clk)
    if (rst) ready <= 1'b0;
    else     ready <= valid && !ready;      // READY one cycle after it sees VALID
endmodule

// Manager: sends the 8 beats 0..7.
module axi_mgr (input wire clk, rst, input wire ready, output reg valid, output reg [7:0] data, output reg done);
  reg [3:0] n;
  always @(posedge clk)
    if (rst) begin valid <= 1'b0; data <= 8'd0; n <= 4'd0; done <= 1'b0; end
    else if (!done) begin
      valid <= 1'b1;                          // data is ready: assert VALID, do not wait for READY
      if (valid && ready) begin
        data <= data + 8'd1; n <= n + 4'd1;
        if (n == 4'd7) begin valid <= 1'b0; done <= 1'b1; end
      end
    end
endmodule
""",
 tb="module tb;\n" + CLK + """  wire valid, ready, done; wire [7:0] data;
  reg pv = 0; reg [7:0] pd; integer beats = 0, errors = 0, rule = 0;
  axi_mgr mgr (.clk(clk), .rst(rst), .ready(ready), .valid(valid), .data(data), .done(done));
  axi_sub sub (.clk(clk), .rst(rst), .valid(valid), .data(data), .ready(ready));
  always @(posedge clk) if (!rst) begin
    if (pv && !(valid && data == pd)) rule = rule + 1;            // VALID dropped or data changed before the handshake
    if (valid && ready) begin
      $display("cycle %0d: beat %0d", cyc, data);
      if (data !== beats) errors = errors + 1;
      beats = beats + 1;
    end
    pv = valid && !ready; pd = data;
  end
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    repeat (2) @(negedge clk); rst = 0;
    repeat (100) @(negedge clk);
    if (beats == 8 && errors == 0 && rule == 0) $display("PASS: 8 beats transferred, no deadlock");
    else if (beats == 0) $display("FAIL: deadlock: no handshake in 100 cycles (VALID=%b READY=%b)", valid, ready);
    else $display("FAIL: %0d beats, %0d out of order, %0d VALID/data stability violations", beats, errors, rule);
    $finish;
  end
endmodule
""",
 quiz=[dict(q="Which is allowed by the AXI spec?", options=["The source waits for READY before asserting VALID", "The destination waits for VALID before asserting READY", "Both", "Neither"], answer=1, explain="Only the destination may wait. The source must assert VALID independently of READY."),
       dict(q="When does an AXI transfer happen?", options=["When VALID rises", "When READY rises", "On a rising clock edge where VALID and READY are both high", "One cycle after VALID"], answer=2, explain="The handshake completes on the clock edge where both are high.")]),

dict(id="soc-axi-stable", title="Don't drop VALID: AXI-Stream source",
 problem="This AXI-Stream source has data only on some cycles. It breaks two rules under backpressure: it drops VALID before the beat is taken, and it moves to the next value while READY is low. The sink sees gaps and repeated or missing numbers.",
 tasks=["Once VALID is high it must stay high, with the same data, until a cycle where READY is high.", "Load a new beat only when the output is free: no beat, or the beat is taken this cycle.", "Send 0, 1, 2, ... with no gaps in the numbers. The sink drives a random READY for 400 cycles."],
 learn="AXI-Stream rule: after VALID rises, VALID and TDATA must hold until the handshake. The standard pattern: load when (!valid || ready).",
 design="""// AXI-Stream source: sends 0, 1, 2, ... whenever it has data.
module stream_src (input wire clk, rst, input wire ready, output reg valid, output reg [7:0] data);
  reg [7:0] lfsr; reg [7:0] nxt;
  wire have = lfsr[0] | lfsr[3];          // given: on some cycles there is no new data
  always @(posedge clk) if (rst) lfsr <= 8'hA5; else lfsr <= {lfsr[6:0], lfsr[7] ^ lfsr[5] ^ lfsr[4] ^ lfsr[3]};
  // TODO: breaks the AXI-Stream rules under backpressure
  always @(posedge clk)
    if (rst) begin valid <= 1'b0; data <= 8'd0; nxt <= 8'd0; end
    else begin
      valid <= have;
      if (have) begin data <= nxt; nxt <= nxt + 8'd1; end
    end
endmodule
""",
 sol="""// AXI-Stream source: sends 0, 1, 2, ... whenever it has data.
module stream_src (input wire clk, rst, input wire ready, output reg valid, output reg [7:0] data);
  reg [7:0] lfsr; reg [7:0] nxt;
  wire have = lfsr[0] | lfsr[3];          // given: on some cycles there is no new data
  always @(posedge clk) if (rst) lfsr <= 8'hA5; else lfsr <= {lfsr[6:0], lfsr[7] ^ lfsr[5] ^ lfsr[4] ^ lfsr[3]};
  always @(posedge clk)
    if (rst) begin valid <= 1'b0; data <= 8'd0; nxt <= 8'd0; end
    else if (!valid || ready) begin       // output free: nothing waiting, or it is taken now
      valid <= have;
      if (have) begin data <= nxt; nxt <= nxt + 8'd1; end
    end                                   // else hold VALID and data
endmodule
""",
 tb="module tb;\n" + CLK + """  reg ready = 0; wire valid; wire [7:0] data;
  reg pv = 0; reg [7:0] pd; integer beats = 0, errors = 0, rule = 0;
  stream_src dut (.clk(clk), .rst(rst), .ready(ready), .valid(valid), .data(data));
  always @(posedge clk) if (!rst) begin
    if (pv && !(valid && data == pd)) begin
      if (rule < 4) $display("cycle %0d: rule broken: VALID or data changed before READY (had %0d)", cyc, pd);
      rule = rule + 1;
    end
    if (valid && ready) begin
      if (data !== beats[7:0]) begin if (errors < 4) $display("cycle %0d: got %0d, expected %0d", cyc, data, beats[7:0]); errors = errors + 1; end
      beats = beats + 1;
    end
    pv = valid && !ready; pd = data;
  end
  always @(negedge clk) ready = ($random & 3) != 0;      // READY high 3 cycles in 4
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    repeat (2) @(negedge clk); rst = 0;
    repeat (400) @(negedge clk);
    $display("%0d beats received, %0d out of sequence, %0d rule violations", beats, errors, rule);
    if (beats > 100 && errors == 0 && rule == 0) $display("PASS: the stream follows the VALID/READY rules");
    else $display("FAIL");
    $finish;
  end
endmodule
""",
 quiz=[dict(q="VALID is high and READY is low. What may the source do next cycle?", options=["Drop VALID", "Change TDATA", "Keep VALID and TDATA unchanged", "Assert TLAST"], answer=2, explain="Once asserted, VALID and the payload must hold until the handshake."),
       dict(q="When may the source load a new beat?", options=["Every cycle", "When READY is low", "When !VALID or READY", "Only after reset"], answer=2, explain="The output register is free if it is empty or being emptied this cycle.")]),

dict(id="soc-axi-skid", title="Skid buffer: registered READY without losing data",
 problem="Long AXI paths need a register slice, and READY must come from a flop to break the combinational path back to the source. Registering READY makes it one cycle late: when the sink stops, the source has already sent one more beat. This stage has nowhere to put that beat, so it overwrites the one in the output register.",
 tasks=["Add a one-entry skid register: when the output is stalled and a beat arrives, park it there.", "in_ready must stay a flop output: it may not change when out_ready changes in the middle of a cycle.", "Full throughput: when the sink is always ready, one beat per cycle.", "100 beats go through with random backpressure, all in order."],
 learn="A skid buffer (two-entry register slice) gives registered READY and full throughput: in_ready = !skid_full. It is the core of an AXI register slice.",
 design="""// AXI register slice stage. in_ready must be a flop output (timing rule for this block).
module reg_slice (
  input  wire       clk, rst,
  input  wire       in_valid,  input wire [7:0] in_data,  output reg in_ready,
  output reg        out_valid, output reg [7:0] out_data, input wire out_ready);
  // TODO: in_ready is one cycle late, so a beat arriving while the output is stalled overwrites out_data
  always @(posedge clk)
    if (rst) begin in_ready <= 1'b0; out_valid <= 1'b0; out_data <= 8'd0; end
    else begin
      in_ready <= out_ready;
      if (in_valid && in_ready) begin out_valid <= 1'b1; out_data <= in_data; end
      else if (out_ready) out_valid <= 1'b0;
    end
endmodule
""",
 sol="""// AXI register slice stage. in_ready must be a flop output (timing rule for this block).
module reg_slice (
  input  wire       clk, rst,
  input  wire       in_valid,  input wire [7:0] in_data,  output reg in_ready,
  output reg        out_valid, output reg [7:0] out_data, input wire out_ready);
  reg skid_valid; reg [7:0] skid_data;
  wire in_fire = in_valid && in_ready;
  always @(posedge clk)
    if (rst) begin in_ready <= 1'b0; out_valid <= 1'b0; out_data <= 8'd0; skid_valid <= 1'b0; skid_data <= 8'd0; end
    else begin
      if (out_valid && !out_ready) begin                 // output stalled
        if (in_fire) begin skid_valid <= 1'b1; skid_data <= in_data; end   // park the late beat
      end else begin                                     // output free this cycle
        if (skid_valid) begin out_valid <= 1'b1; out_data <= skid_data; skid_valid <= 1'b0; end
        else if (in_fire) begin out_valid <= 1'b1; out_data <= in_data; end
        else out_valid <= 1'b0;
      end
      // registered READY: accept unless the skid register will be full
      in_ready <= !((out_valid && !out_ready) ? (skid_valid || in_fire) : 1'b0);
    end
endmodule
""",
 tb="module tb;\n" + CLK + """  reg in_valid = 0; reg [7:0] in_data = 0; wire in_ready; wire out_valid; wire [7:0] out_data; reg out_ready = 0;
  integer sent = 0, got = 0, errors = 0, comb = 0, t0, t1; reg phase2 = 0, r0;
  reg_slice dut (.clk(clk), .rst(rst), .in_valid(in_valid), .in_data(in_data), .in_ready(in_ready),
                 .out_valid(out_valid), .out_data(out_data), .out_ready(out_ready));
  // Source: sends 0..99, holds VALID and data until accepted. Gaps only in phase 2.
  always @(posedge clk) if (!rst) begin
    if (in_valid && in_ready) begin
      sent = sent + 1; in_data <= in_data + 1;
      in_valid <= (sent < 100) && (!phase2 || ($random & 1));
    end else if (!in_valid) in_valid <= (sent < 100) && (!phase2 || ($random & 1));
  end
  // Sink: checks order; always ready in phase 1, random READY in phase 2
  always @(posedge clk) if (!rst && out_valid && out_ready) begin
    if (out_data !== got[7:0]) begin if (errors < 4) $display("cycle %0d: got %0d, expected %0d (a beat was lost or repeated)", cyc, out_data, got[7:0]); errors = errors + 1; end
    got = got + 1;
  end
  always @(negedge clk) if (phase2) begin
    r0 = in_ready; out_ready = ($random & 3) != 0; #1;
    if (in_ready !== r0) comb = comb + 1;               // in_ready changed with out_ready: not a flop
  end
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    repeat (2) @(negedge clk); rst = 0; out_ready = 1;
    t0 = cyc; while (got < 30 && cyc < t0 + 200) @(negedge clk); t1 = cyc;
    $display("phase 1 (sink always ready): 30 beats in %0d cycles", t1 - t0);
    phase2 = 1;
    while (got < 100 && cyc < t1 + 2000) @(negedge clk);
    $display("phase 2 (random backpressure): %0d of 100 beats received in order, %0d errors", got, errors);
    if (comb) $display("in_ready changed combinationally with out_ready %0d times", comb);
    if (got == 100 && errors == 0 && comb == 0 && t1 - t0 <= 35) $display("PASS: no beat lost, registered READY, full throughput");
    else $display("FAIL");
    $finish;
  end
endmodule
""",
 quiz=[dict(q="Why does a registered READY need a skid register?", options=["To save power", "READY reaches the source one cycle late, so one more beat can arrive after the sink stalls", "To reorder beats", "To double the clock rate"], answer=1, explain="With a one-cycle-late READY, at most one beat arrives that has no place in the output register."),
       dict(q="With a skid buffer and a sink that is always ready, the throughput is:", options=["One beat every two cycles", "One beat per cycle", "It depends on the data", "Zero"], answer=1, explain="The skid register is only used under backpressure; otherwise beats flow every cycle.")]),

dict(id="soc-axi-burst", title="Burst address calculator: FIXED, INCR, WRAP",
 problem="An AXI burst sends one address for up to 256 beats; the subordinate works out every beat address from AxADDR, AxLEN, AxSIZE and AxBURST. This calculator only handles aligned INCR bursts.",
 tasks=["burst = 0 FIXED: every beat uses the start address (a FIFO register).", "burst = 1 INCR: beat 0 uses addr; later beats are aligned to the transfer size: aligned + n * bytes.", "burst = 2 WRAP: the burst wraps at a boundary of (len + 1) * bytes. Example: WRAP4 of 4-byte beats from 0x38 gives 0x38, 0x3C, 0x30, 0x34.", "The testbench compares 3,000 random bursts with a reference."],
 learn="bytes = 2^AxSIZE. WRAP lower boundary = floor(addr / (bytes x beats)) x (bytes x beats). WRAP is used for cache-line fills that start at the critical word.",
 design="""// Address of beat n (0 .. len) of an AXI burst.
module axi_beat_addr (
  input  wire [31:0] addr,     // AxADDR
  input  wire [7:0]  len,      // AxLEN: beats - 1
  input  wire [2:0]  size,     // AxSIZE: bytes per beat = 2**size
  input  wire [1:0]  burst,    // AxBURST: 0 FIXED, 1 INCR, 2 WRAP
  input  wire [7:0]  n,
  output reg  [31:0] beat_addr);
  // TODO: only right for INCR bursts that start aligned
  always @* beat_addr = addr + n * (32'd1 << size);
endmodule
""",
 sol="""// Address of beat n (0 .. len) of an AXI burst.
module axi_beat_addr (
  input  wire [31:0] addr,     // AxADDR
  input  wire [7:0]  len,      // AxLEN: beats - 1
  input  wire [2:0]  size,     // AxSIZE: bytes per beat = 2**size
  input  wire [1:0]  burst,    // AxBURST: 0 FIXED, 1 INCR, 2 WRAP
  input  wire [7:0]  n,
  output reg  [31:0] beat_addr);
  reg [31:0] bytes, aligned, total, lower;
  always @* begin
    bytes   = 32'd1 << size;
    aligned = (addr >> size) << size;
    total   = bytes * (len + 32'd1);
    lower   = (addr / total) * total;
    case (burst)
      2'd0:    beat_addr = addr;                                        // FIXED
      2'd2:    beat_addr = lower + ((addr - lower + n * bytes) % total); // WRAP
      default: beat_addr = (n == 0) ? addr : aligned + n * bytes;       // INCR
    endcase
  end
endmodule
""",
 tb="""module tb;
  reg [31:0] addr; reg [7:0] len, n; reg [2:0] size; reg [1:0] burst; wire [31:0] beat_addr;
  integer i, errors = 0; reg [31:0] e, bytes, total, lower;
  axi_beat_addr dut (.addr(addr), .len(len), .size(size), .burst(burst), .n(n), .beat_addr(beat_addr));
  function [31:0] golden(input [31:0] a, input [7:0] l, input [2:0] s, input [1:0] b, input [7:0] k);
    begin
      bytes = 1 << s; total = bytes * (l + 1); lower = (a / total) * total;
      if (b == 0) golden = a;
      else if (b == 2) golden = lower + ((a - lower + k * bytes) % total);
      else golden = (k == 0) ? a : ((a >> s) << s) + k * bytes;
    end
  endfunction
  task show(input [31:0] a, input [7:0] l, input [2:0] s, input [1:0] b, input [8*5:1] nm);
    integer k;
    begin
      $write("%0s len=%0d size=%0d from 0x%h:", nm, l + 1, 1 << s, a);
      addr = a; len = l; size = s; burst = b;
      for (k = 0; k <= l; k = k + 1) begin n = k; #1; $write(" %h", beat_addr[7:0]); end
      $display("");
    end
  endtask
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    show(32'h38, 3, 2, 2, "WRAP"); show(32'h22, 3, 2, 1, "INCR"); show(32'h40, 3, 2, 0, "FIXED");
    for (i = 0; i < 3000; i = i + 1) begin
      burst = i % 3; size = {$random} % 4;
      if (burst == 2) begin len = (1 << ({$random} % 4 + 1)) - 1; addr = ({$random} % 4096) & ~((32'd1 << size) - 1); end
      else begin len = {$random} % 16; addr = {$random} % 4096; end
      n = {$random} % (len + 1); #1;
      e = golden(addr, len, size, burst, n);
      if (beat_addr !== e) begin
        if (errors < 5) $display("  burst=%0d len=%0d size=%0d addr=0x%h beat %0d: got 0x%h, expected 0x%h", burst, len, size, addr, n, beat_addr, e);
        errors = errors + 1;
      end
    end
    if (errors == 0) $display("PASS: all 3000 beat addresses match the AXI rules");
    else $display("FAIL: %0d of 3000 beat addresses wrong", errors);
    $finish;
  end
endmodule
""",
 quiz=[dict(q="WRAP4 burst, 4-byte beats, start 0x38. Beat addresses?", options=["38, 3C, 40, 44", "38, 3C, 30, 34", "30, 34, 38, 3C", "38, 38, 38, 38"], answer=1, explain="The wrap boundary is 16 bytes: 0x30 to 0x3F."),
       dict(q="Which burst type suits writing to a FIFO data register?", options=["INCR", "WRAP", "FIXED", "None"], answer=2, explain="FIXED keeps the same address for every beat.")]),

dict(id="soc-axi-wstrb", title="WSTRB and byte lanes: narrow writes",
 problem="On a 32-bit AXI bus, a byte or halfword write uses only some byte lanes, and WSTRB says which. The master side here puts every value on lanes 0..1 with all strobes on, and the memory ignores WSTRB. A halfword write to 0x06 wipes the bytes around it.",
 tasks=["narrow_write: shift the data to the lanes of the address (lane = addr[1:0]) and set WSTRB for the 1, 2 or 4 bytes written.", "axi_mem32: update only the bytes whose WSTRB bit is 1.", "The testbench fills memory with known words, does byte and halfword writes, and checks every word."],
 learn="Byte lane k carries WDATA[8k+7:8k]. A narrow write to address A uses lanes starting at A mod 4; WSTRB marks them, and the slave must not touch the other bytes.",
 design="""// Master side: place a narrow write on the 32-bit bus.
module narrow_write (
  input  wire [7:0]  addr,      // byte address
  input  wire [1:0]  size,      // 0 byte, 1 halfword, 2 word
  input  wire [31:0] data,      // value, right-aligned
  output reg  [31:0] wdata,
  output reg  [3:0]  wstrb);
  // TODO: put the bytes on the lanes of the address and strobe only those lanes
  always @* begin wdata = data; wstrb = 4'b1111; end
endmodule

// 32-bit memory (64 words).
module axi_mem32 (
  input  wire        clk, we,
  input  wire [7:0]  waddr,
  input  wire [31:0] wdata,
  input  wire [3:0]  wstrb,
  input  wire [7:0]  raddr,
  output wire [31:0] rdata);
  reg [31:0] mem [0:63];
  // TODO: WSTRB is ignored
  always @(posedge clk) if (we) mem[waddr[7:2]] <= wdata;
  assign rdata = mem[raddr[7:2]];
endmodule
""",
 sol="""// Master side: place a narrow write on the 32-bit bus.
module narrow_write (
  input  wire [7:0]  addr,      // byte address
  input  wire [1:0]  size,      // 0 byte, 1 halfword, 2 word
  input  wire [31:0] data,      // value, right-aligned
  output reg  [31:0] wdata,
  output reg  [3:0]  wstrb);
  always @* begin
    wdata = data << (8 * addr[1:0]);
    case (size)
      2'd0:    wstrb = 4'b0001 << addr[1:0];
      2'd1:    wstrb = 4'b0011 << addr[1:0];
      default: wstrb = 4'b1111;
    endcase
  end
endmodule

// 32-bit memory (64 words).
module axi_mem32 (
  input  wire        clk, we,
  input  wire [7:0]  waddr,
  input  wire [31:0] wdata,
  input  wire [3:0]  wstrb,
  input  wire [7:0]  raddr,
  output wire [31:0] rdata);
  reg [31:0] mem [0:63];
  wire [31:0] old = mem[waddr[7:2]];
  always @(posedge clk)
    if (we) mem[waddr[7:2]] <= { wstrb[3] ? wdata[31:24] : old[31:24],
                                 wstrb[2] ? wdata[23:16] : old[23:16],
                                 wstrb[1] ? wdata[15:8]  : old[15:8],
                                 wstrb[0] ? wdata[7:0]   : old[7:0] };
  assign rdata = mem[raddr[7:2]];
endmodule
""",
 tb="""module tb;
  reg clk = 0; always #5 clk = ~clk;
  reg [7:0] addr; reg [1:0] size; reg [31:0] data; wire [31:0] wdata, rdata; wire [3:0] wstrb;
  reg we = 0; reg [7:0] raddr; integer i, errors = 0;
  narrow_write nw (.addr(addr), .size(size), .data(data), .wdata(wdata), .wstrb(wstrb));
  axi_mem32 mem (.clk(clk), .we(we), .waddr(addr), .wdata(wdata), .wstrb(wstrb), .raddr(raddr), .rdata(rdata));
  task wr(input [7:0] a, input [1:0] s, input [31:0] d);
    begin
      @(negedge clk); addr = a; size = s; data = d; we = 1; #1;
      $display("write %0s 0x%h to 0x%h: WDATA=0x%h WSTRB=%b", s == 0 ? "byte    " : s == 1 ? "halfword" : "word    ", d, a, wdata, wstrb);
      @(negedge clk); we = 0;
    end
  endtask
  task chk(input [7:0] a, input [31:0] e);
    begin raddr = a; #1; $display("  word 0x%h = 0x%h %0s", a, rdata, rdata === e ? "" : "  <-- expected different");
      if (rdata !== e) errors = errors + 1; end
  endtask
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    wr(8'h04, 2, 32'h4433_2211); wr(8'h08, 2, 32'h8877_6655); wr(8'h0C, 2, 32'hCCBB_AA99);
    wr(8'h06, 1, 32'h0000_BEEF);      // halfword to lanes 2-3 of word 0x04
    wr(8'h09, 0, 32'h0000_005A);      // byte to lane 1 of word 0x08
    wr(8'h0C, 0, 32'h0000_0077);      // byte to lane 0 of word 0x0C
    @(negedge clk);
    chk(8'h04, 32'hBEEF_2211); chk(8'h08, 32'h8877_5A55); chk(8'h0C, 32'hCCBB_AA77);
    if (errors == 0) $display("PASS: narrow writes touch only their byte lanes");
    else $display("FAIL: %0d of 3 words corrupted", errors);
    $finish;
  end
endmodule
""",
 quiz=[dict(q="A halfword write to address 0x06 on a 32-bit bus. Which WSTRB?", options=["0011", "1100", "0110", "1111"], answer=1, explain="0x06 mod 4 = 2, so the halfword uses lanes 2 and 3."),
       dict(q="Which WDATA bits carry byte lane 1?", options=["[7:0]", "[15:8]", "[23:16]", "[31:24]"], answer=1, explain="Lane k is WDATA[8k+7:8k].")]),

dict(id="soc-axi-rw", title="Independent read and write channels",
 problem="AXI has separate read and write channels so a slow write does not hold up reads. This register slave takes 8 cycles to commit a write, and it refuses read addresses until the write is done. A latency-critical read (an interrupt status register) waits behind every write.",
 tasks=["Decouple the read path: ARREADY must not depend on the write path.", "Keep one read at a time: accept a new read address only when no read data is waiting.", "Pass when a read issued during a write returns in 3 cycles or less, with the right data, and the write still completes."],
 learn="AW/W/B and AR/R are independent channels. A subordinate can serve reads while a write is in flight; ordering between reads and writes is the manager's job (wait for B before reading the same address).",
 design="""// AXI-Lite style register slave (4 registers). Write path given: a write takes 8 cycles to commit.
module reg_slave (
  input  wire        clk, rst,
  input  wire        awvalid, input wire [3:0] awaddr, output wire awready,
  input  wire        wvalid,  input wire [31:0] wdata,  output wire wready,
  output reg         bvalid,  input wire bready,
  input  wire        arvalid, input wire [3:0] araddr, output wire arready,
  output reg         rvalid,  output reg [31:0] rdata,  input wire rready);
  reg [31:0] regs [0:3]; reg wbusy; reg [3:0] wcnt; reg [1:0] wa; reg [31:0] wd; integer i;
  assign awready = !wbusy && awvalid && wvalid;     // takes AW and W together
  assign wready  = awready;
  always @(posedge clk)
    if (rst) begin wbusy <= 0; bvalid <= 0; wcnt <= 0; for (i = 0; i < 4; i = i + 1) regs[i] <= 32'h0; end
    else begin
      if (awready) begin wbusy <= 1; wcnt <= 0; wa <= awaddr[3:2]; wd <= wdata; end
      else if (wbusy && !bvalid) begin wcnt <= wcnt + 1; if (wcnt == 7) begin regs[wa] <= wd; bvalid <= 1; end end
      if (bvalid && bready) begin bvalid <= 0; wbusy <= 0; end
    end
  // Read path
  assign arready = !wbusy && !rvalid;                // TODO: reads wait for writes
  always @(posedge clk)
    if (rst) rvalid <= 0;
    else if (arvalid && arready) begin rvalid <= 1; rdata <= regs[araddr[3:2]]; end
    else if (rvalid && rready) rvalid <= 0;
endmodule
""",
 sol="""// AXI-Lite style register slave (4 registers). Write path given: a write takes 8 cycles to commit.
module reg_slave (
  input  wire        clk, rst,
  input  wire        awvalid, input wire [3:0] awaddr, output wire awready,
  input  wire        wvalid,  input wire [31:0] wdata,  output wire wready,
  output reg         bvalid,  input wire bready,
  input  wire        arvalid, input wire [3:0] araddr, output wire arready,
  output reg         rvalid,  output reg [31:0] rdata,  input wire rready);
  reg [31:0] regs [0:3]; reg wbusy; reg [3:0] wcnt; reg [1:0] wa; reg [31:0] wd; integer i;
  assign awready = !wbusy && awvalid && wvalid;     // takes AW and W together
  assign wready  = awready;
  always @(posedge clk)
    if (rst) begin wbusy <= 0; bvalid <= 0; wcnt <= 0; for (i = 0; i < 4; i = i + 1) regs[i] <= 32'h0; end
    else begin
      if (awready) begin wbusy <= 1; wcnt <= 0; wa <= awaddr[3:2]; wd <= wdata; end
      else if (wbusy && !bvalid) begin wcnt <= wcnt + 1; if (wcnt == 7) begin regs[wa] <= wd; bvalid <= 1; end end
      if (bvalid && bready) begin bvalid <= 0; wbusy <= 0; end
    end
  // Read path: independent of the write channel
  assign arready = !rvalid;
  always @(posedge clk)
    if (rst) rvalid <= 0;
    else if (arvalid && arready) begin rvalid <= 1; rdata <= regs[araddr[3:2]]; end
    else if (rvalid && rready) rvalid <= 0;
endmodule
""",
 tb="module tb;\n" + CLK + """  reg awvalid = 0, wvalid = 0, bready = 1, arvalid = 0, rready = 1; reg [3:0] awaddr = 0, araddr = 0; reg [31:0] wdata = 0;
  wire awready, wready, bvalid, arready, rvalid; wire [31:0] rdata;
  integer t, lat = -1, wdone = -1, errors = 0; reg [31:0] got;
  reg_slave dut (.clk(clk), .rst(rst), .awvalid(awvalid), .awaddr(awaddr), .awready(awready), .wvalid(wvalid), .wdata(wdata), .wready(wready),
    .bvalid(bvalid), .bready(bready), .arvalid(arvalid), .araddr(araddr), .arready(arready), .rvalid(rvalid), .rdata(rdata), .rready(rready));
  task write(input [3:0] a, input [31:0] d);
    begin
      @(negedge clk); awvalid = 1; wvalid = 1; awaddr = a; wdata = d;
      @(posedge clk); while (!awready) @(posedge clk);
      @(negedge clk); awvalid = 0; wvalid = 0;
    end
  endtask
  always @(posedge clk) if (bvalid && bready) wdone = cyc;
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    repeat (2) @(negedge clk); rst = 0;
    write(4'h4, 32'h0000_1111); repeat (12) @(negedge clk);       // IRQ status register = 0x1111
    $display("cycle %0d: write 0xABCD to reg 0 starts (8 cycles)", cyc);
    write(4'h0, 32'h0000_ABCD); wdone = -1;
    @(negedge clk); arvalid = 1; araddr = 4'h4; t = cyc;
    $display("cycle %0d: read of the IRQ status register issued", cyc);
    @(posedge clk); while (!arready && cyc < t + 40) @(posedge clk);
    @(negedge clk); arvalid = 0;
    while (!rvalid && cyc < t + 40) @(negedge clk);
    lat = cyc - t; got = rdata;
    $display("cycle %0d: read data 0x%h after %0d cycles", cyc, got, lat);
    while (wdone < 0 && cyc < t + 60) @(negedge clk);
    $display("write response at cycle %0d", wdone);
    if (got === 32'h1111 && lat <= 3 && wdone > 0) $display("PASS: the read is not blocked by the write");
    else if (got !== 32'h1111) $display("FAIL: read returned 0x%h", got);
    else $display("FAIL: the read waited %0d cycles behind the write", lat);
    $finish;
  end
endmodule
""",
 quiz=[dict(q="Which AXI channels carry a write?", options=["AR and R", "AW, W and B", "AW and R", "W only"], answer=1, explain="Write address, write data and write response."),
       dict(q="A manager writes X then reads X. How does it make sure the read sees the new value?", options=["AXI orders them automatically", "It waits for the B response before issuing the read", "It uses the same ID", "It sets AxCACHE"], answer=1, explain="Reads and writes are independent; the manager orders them by waiting for B.")]),

dict(id="soc-axi-id", title="Out-of-order responses: match by ID",
 problem="A manager issues several reads with different ARIDs. The interconnect may return the responses in any order across IDs (only same-ID responses stay in order). This tracker assumes responses come back in request order, so it pairs data with the wrong address.",
 tasks=["On each AR handshake, record the address against ARID.", "On each R beat, look up the address by RID.", "Two rounds of 4 reads come back in orders 2,0,3,1 and 1,3,0,2."],
 learn="AXI IDs let a subordinate or interconnect reorder responses from different IDs. Managers and scoreboards match responses by ID, not by arrival order.",
 design="""// Which request does each read response belong to?
module rd_tracker (
  input  wire       clk, rst,
  input  wire       ar_fire, input wire [1:0] arid, input wire [7:0] araddr,
  input  wire       r_fire,  input wire [1:0] rid,
  output wire [7:0] r_addr);           // address of the request that this R beat answers
  // TODO: assumes responses return in request order
  reg [7:0] q [0:3]; reg [1:0] wp, rp;
  always @(posedge clk)
    if (rst) begin wp <= 0; rp <= 0; end
    else begin
      if (ar_fire) begin q[wp] <= araddr; wp <= wp + 1; end
      if (r_fire) rp <= rp + 1;
    end
  assign r_addr = q[rp];
endmodule
""",
 sol="""// Which request does each read response belong to?
module rd_tracker (
  input  wire       clk, rst,
  input  wire       ar_fire, input wire [1:0] arid, input wire [7:0] araddr,
  input  wire       r_fire,  input wire [1:0] rid,
  output wire [7:0] r_addr);           // address of the request that this R beat answers
  reg [7:0] by_id [0:3];               // one outstanding read per ID
  always @(posedge clk)
    if (ar_fire) by_id[arid] <= araddr;
  assign r_addr = by_id[rid];
endmodule
""",
 tb="module tb;\n" + CLK + """  reg ar_fire = 0, r_fire = 0; reg [1:0] arid = 0, rid = 0; reg [7:0] araddr = 0; wire [7:0] r_addr;
  reg [7:0] issued [0:3]; reg [1:0] ord [0:7]; integer k, round, errors = 0;
  reg [31:0] rdata;
  rd_tracker dut (.clk(clk), .rst(rst), .ar_fire(ar_fire), .arid(arid), .araddr(araddr), .r_fire(r_fire), .rid(rid), .r_addr(r_addr));
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    ord[0] = 2; ord[1] = 0; ord[2] = 3; ord[3] = 1; ord[4] = 1; ord[5] = 3; ord[6] = 0; ord[7] = 2;
    repeat (2) @(negedge clk); rst = 0;
    for (round = 0; round < 2; round = round + 1) begin
      for (k = 0; k < 4; k = k + 1) begin       // 4 reads, IDs 0..3
        issued[k] = 8'h10 * (k + 1) + round * 8'h80;
        ar_fire = 1; arid = k; araddr = issued[k];
        $display("AR  id=%0d addr=0x%h", k, araddr);
        @(negedge clk);
      end
      ar_fire = 0; repeat (3) @(negedge clk);
      for (k = 0; k < 4; k = k + 1) begin       // responses out of order
        rid = ord[round * 4 + k]; rdata = {24'hDA7A00, issued[rid]};   // memory returns data tagged with its address
        r_fire = 1; #1;
        $display("R   id=%0d data=0x%h -> tracker says addr 0x%h %0s", rid, rdata, r_addr, r_addr === rdata[7:0] ? "" : "  <-- wrong request");
        if (r_addr !== rdata[7:0]) errors = errors + 1;
        @(negedge clk);
      end
      r_fire = 0; repeat (2) @(negedge clk);
    end
    if (errors == 0) $display("PASS: every response matched to its request by ID");
    else $display("FAIL: %0d of 8 responses matched to the wrong request", errors);
    $finish;
  end
endmodule
""",
 quiz=[dict(q="Which responses must stay in order in AXI?", options=["All responses", "Responses with the same ID", "Responses with different IDs", "None"], answer=1, explain="Same-ID transactions complete in order; different IDs may be reordered."),
       dict(q="Why do managers use several IDs?", options=["To make transfers wider", "To let independent transactions complete out of order and hide slow subordinates", "To save wires", "IDs are only for debug"], answer=1, explain="A fast response need not wait behind a slow one if they use different IDs.")]),

dict(id="soc-axi-arb", title="Interconnect arbiter: stop the starvation",
 problem="Three managers share one subordinate through the interconnect. The arbiter uses fixed priority (M0 over M1 over M2). M0 and M1 always have traffic, so M2, the DMA engine, never gets the bus.",
 tasks=["Make the arbiter round-robin: after a transaction ends (done), search for the next requester starting after the master that just finished.", "gnt stays one-hot and held until done. Grant only masters that request.", "Pass when no master waits for more than 2 other transactions while it is requesting."],
 learn="Round-robin gives each requester a turn: the most recent winner becomes the lowest priority. Fixed priority is only safe when the high-priority traffic is bounded.",
 design="""// Arbiter for 3 managers. gnt is one-hot and is held until done (end of the transaction).
module rr_arb (input wire clk, rst, input wire [2:0] req, input wire done, output reg [2:0] gnt);
  // TODO: fixed priority: M2 starves while M0 and M1 keep requesting
  always @(posedge clk)
    if (rst) gnt <= 3'b000;
    else if (gnt == 3'b000 || done) begin
      if      (req[0]) gnt <= 3'b001;
      else if (req[1]) gnt <= 3'b010;
      else if (req[2]) gnt <= 3'b100;
      else             gnt <= 3'b000;
    end
endmodule
""",
 sol="""// Arbiter for 3 managers. gnt is one-hot and is held until done (end of the transaction).
module rr_arb (input wire clk, rst, input wire [2:0] req, input wire done, output reg [2:0] gnt);
  reg [1:0] last; reg [1:0] c; reg found; integer k;
  always @(posedge clk)
    if (rst) begin gnt <= 3'b000; last <= 2'd2; end
    else if (gnt == 3'b000 || done) begin
      found = 1'b0; gnt <= 3'b000;
      for (k = 1; k <= 3; k = k + 1) begin
        c = (last + k) % 3;                       // start after the last winner
        if (!found && req[c]) begin found = 1'b1; gnt <= 3'b001 << c; last <= c; end
      end
    end
endmodule
""",
 tb="module tb;\n" + CLK + """  reg [2:0] req = 0; wire [2:0] gnt; reg [1:0] cnt = 0; wire done = (gnt != 0) && cnt == 2;
  integer wait_n [0:2]; integer worst [0:2]; integer wins [0:2]; integer i, errors = 0, tx = 0;
  rr_arb dut (.clk(clk), .rst(rst), .req(req), .done(done), .gnt(gnt));
  always @(posedge clk) if (!rst) begin
    if (gnt != 0) cnt <= (cnt == 2) ? 0 : cnt + 1;            // each transaction takes 3 cycles
    if (gnt != 0 && cnt == 0) begin                            // a transaction starts
      tx = tx + 1;
      if ((gnt & (gnt - 1)) != 0 || (gnt & ~req) != 0) errors = errors + 1;
      for (i = 0; i < 3; i = i + 1)
        if (gnt[i]) begin wins[i] = wins[i] + 1; wait_n[i] = 0; end
        else if (req[i]) begin wait_n[i] = wait_n[i] + 1; if (wait_n[i] > worst[i]) worst[i] = wait_n[i]; end
    end
  end
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    for (i = 0; i < 3; i = i + 1) begin wait_n[i] = 0; worst[i] = 0; wins[i] = 0; end
    repeat (2) @(negedge clk); rst = 0;
    req = 3'b011;                                  // the CPUs: always busy
    repeat (10) @(negedge clk); req = 3'b111;      // the DMA starts
    repeat (180) @(negedge clk);
    for (i = 0; i < 3; i = i + 1) $display("M%0d: %0d transactions, waited at most %0d other transactions", i, wins[i], worst[i]);
    if (errors) $display("FAIL: %0d grants were not one-hot or went to a master that was not requesting", errors);
    else if (worst[0] <= 2 && worst[1] <= 2 && worst[2] <= 2 && wins[2] > 5) $display("PASS: round-robin, nobody starves");
    else $display("FAIL: a master starved");
    $finish;
  end
endmodule
""",
 quiz=[dict(q="With round-robin and three masters always requesting, how many other transactions can one master wait for at most?", options=["0", "1", "2", "Unbounded"], answer=2, explain="Each of the other two gets one turn before it is served again."),
       dict(q="Why can fixed priority starve a master?", options=["It is slower", "A higher-priority master that always requests wins every arbitration", "It needs more gates", "It ignores done"], answer=1, explain="With unbounded high-priority traffic the low-priority master never wins.")]),

dict(id="soc-axil-regs", title="AXI-Lite register block: AW and W in any order",
 problem="AXI-Lite write address (AW) and write data (W) are separate channels: a manager may send AW first, W first, or both together. This register block accepts both channels independently but only writes when they arrive in the same cycle, so the other two orders lose the write. It also answers OKAY to an address with no register.",
 tasks=["Remember AW and W separately when each handshake happens; write the register once you have both.", "Do not accept a second AW or W until the B response is sent.", "Write strobes: update only the bytes with WSTRB = 1.", "Address 0x10 or above: no register, answer BRESP = SLVERR (2'b10). The read path is given."],
 learn="A subordinate must accept AW and W in any order and send B only after both. Registers outside the map return SLVERR so software sees a bus error instead of a silent no-op.",
 design="""// AXI-Lite register block: 4 registers at 0x00, 0x04, 0x08, 0x0C.
module axil_regs (
  input  wire        clk, rst,
  input  wire        awvalid, input wire [7:0] awaddr, output wire awready,
  input  wire        wvalid,  input wire [31:0] wdata, input wire [3:0] wstrb, output wire wready,
  output reg         bvalid,  output reg [1:0] bresp,  input wire bready,
  input  wire        arvalid, input wire [7:0] araddr, output wire arready,
  output reg         rvalid,  output reg [31:0] rdata, output reg [1:0] rresp, input wire rready);
  reg [31:0] regs [0:3]; integer i;
  // ---- Write path. TODO: only works when AW and W arrive in the same cycle; no SLVERR; no WSTRB
  assign awready = !bvalid;
  assign wready  = !bvalid;
  always @(posedge clk)
    if (rst) begin bvalid <= 0; bresp <= 0; for (i = 0; i < 4; i = i + 1) regs[i] <= 0; end
    else begin
      if (awvalid && awready && wvalid && wready) begin
        regs[awaddr[3:2]] <= wdata; bvalid <= 1; bresp <= 2'b00;
      end
      if (bvalid && bready) bvalid <= 0;
    end
  // ---- Read path (given)
  assign arready = !rvalid;
  always @(posedge clk)
    if (rst) begin rvalid <= 0; rresp <= 0; end
    else if (arvalid && arready) begin
      rvalid <= 1;
      if (araddr < 8'h10) begin rdata <= regs[araddr[3:2]]; rresp <= 2'b00; end
      else begin rdata <= 32'h0; rresp <= 2'b10; end
    end
    else if (rvalid && rready) rvalid <= 0;
endmodule
""",
 sol="""// AXI-Lite register block: 4 registers at 0x00, 0x04, 0x08, 0x0C.
module axil_regs (
  input  wire        clk, rst,
  input  wire        awvalid, input wire [7:0] awaddr, output wire awready,
  input  wire        wvalid,  input wire [31:0] wdata, input wire [3:0] wstrb, output wire wready,
  output reg         bvalid,  output reg [1:0] bresp,  input wire bready,
  input  wire        arvalid, input wire [7:0] araddr, output wire arready,
  output reg         rvalid,  output reg [31:0] rdata, output reg [1:0] rresp, input wire rready);
  reg [31:0] regs [0:3]; integer i;
  // ---- Write path: AW and W in any order
  reg aw_ok, w_ok; reg [7:0] aw_a; reg [31:0] w_d; reg [3:0] w_s; reg [31:0] old;
  assign awready = !aw_ok && !bvalid;
  assign wready  = !w_ok && !bvalid;
  always @(posedge clk)
    if (rst) begin bvalid <= 0; bresp <= 0; aw_ok <= 0; w_ok <= 0; for (i = 0; i < 4; i = i + 1) regs[i] <= 0; end
    else begin
      if (awvalid && awready) begin aw_ok <= 1; aw_a <= awaddr; end
      if (wvalid && wready)   begin w_ok <= 1; w_d <= wdata; w_s <= wstrb; end
      if (aw_ok && w_ok && !bvalid) begin
        if (aw_a < 8'h10) begin
          old = regs[aw_a[3:2]];
          regs[aw_a[3:2]] <= { w_s[3] ? w_d[31:24] : old[31:24], w_s[2] ? w_d[23:16] : old[23:16],
                               w_s[1] ? w_d[15:8]  : old[15:8],  w_s[0] ? w_d[7:0]   : old[7:0] };
          bresp <= 2'b00;                         // OKAY
        end else bresp <= 2'b10;                   // SLVERR: no register here
        bvalid <= 1; aw_ok <= 0; w_ok <= 0;
      end
      if (bvalid && bready) bvalid <= 0;
    end
  // ---- Read path (given)
  assign arready = !rvalid;
  always @(posedge clk)
    if (rst) begin rvalid <= 0; rresp <= 0; end
    else if (arvalid && arready) begin
      rvalid <= 1;
      if (araddr < 8'h10) begin rdata <= regs[araddr[3:2]]; rresp <= 2'b00; end
      else begin rdata <= 32'h0; rresp <= 2'b10; end
    end
    else if (rvalid && rready) rvalid <= 0;
endmodule
""",
 tb="module tb;\n" + CLK + """  reg awvalid = 0, wvalid = 0, bready = 0, arvalid = 0, rready = 0;
  reg [7:0] awaddr = 0, araddr = 0; reg [31:0] wdata = 0; reg [3:0] wstrb = 0;
  wire awready, wready, bvalid, arready, rvalid; wire [1:0] bresp, rresp; wire [31:0] rdata;
  integer errors = 0; reg [1:0] br; reg [31:0] rd; reg [1:0] rr; reg tmo;
  axil_regs dut (.clk(clk), .rst(rst), .awvalid(awvalid), .awaddr(awaddr), .awready(awready), .wvalid(wvalid), .wdata(wdata), .wstrb(wstrb),
    .wready(wready), .bvalid(bvalid), .bresp(bresp), .bready(bready), .arvalid(arvalid), .araddr(araddr), .arready(arready),
    .rvalid(rvalid), .rdata(rdata), .rresp(rresp), .rready(rready));
  task send_aw(input [7:0] a); begin awvalid = 1; awaddr = a; @(posedge clk); while (!awready) @(posedge clk); #1 awvalid = 0; end endtask
  task send_w(input [31:0] d, input [3:0] s); begin wvalid = 1; wdata = d; wstrb = s; @(posedge clk); while (!wready) @(posedge clk); #1 wvalid = 0; end endtask
  // order: 0 AW first, 1 W first, 2 together
  task write(input [7:0] a, input [31:0] d, input [3:0] s, input integer order);
    integer t;
    begin
      @(negedge clk);
      fork
        begin if (order == 1) repeat (3) @(negedge clk); send_aw(a); end
        begin if (order == 0) repeat (3) @(negedge clk); send_w(d, s); end
      join
      bready = 1; t = cyc; tmo = 0;
      @(posedge clk); while (!bvalid && cyc < t + 20) @(posedge clk);
      if (!bvalid) tmo = 1;
      br = bresp; #1 bready = 0;
      $display("write 0x%h <- 0x%h strb %b (%0s): %0s", a, d, s, order == 0 ? "AW first" : order == 1 ? "W first " : "together", tmo ? "NO B RESPONSE" : br == 2'b10 ? "SLVERR" : "OKAY");
    end
  endtask
  task read(input [7:0] a);
    begin
      @(negedge clk); arvalid = 1; araddr = a; @(posedge clk); while (!arready) @(posedge clk); #1 arvalid = 0;
      rready = 1; @(posedge clk); while (!rvalid) @(posedge clk); rd = rdata; rr = rresp; #1 rready = 0;
    end
  endtask
  task expect_rd(input [7:0] a, input [31:0] e);
    begin read(a); $display("  read 0x%h = 0x%h %0s", a, rd, rd === e ? "" : "  <-- wrong"); if (rd !== e) errors = errors + 1; end
  endtask
  initial begin
    $dumpfile("dump.vcd"); $dumpvars(0, tb);
    repeat (2) @(negedge clk); rst = 0;
    // AW and W are separate fork branches: the timeout below guards a lost write
    fork begin repeat (2000) @(negedge clk); $display("FAIL: timeout (a channel handshake never happened)"); $finish; end join_none
    write(8'h00, 32'h1111_1111, 4'hF, 2); if (tmo || br !== 0) errors = errors + 1;
    write(8'h04, 32'h2222_2222, 4'hF, 0); if (tmo || br !== 0) errors = errors + 1;
    write(8'h08, 32'h3333_3333, 4'hF, 1); if (tmo || br !== 0) errors = errors + 1;
    write(8'h0C, 32'h4444_4444, 4'hF, 0); if (tmo || br !== 0) errors = errors + 1;
    write(8'h04, 32'hAB00_0000, 4'b1000, 1); if (tmo || br !== 0) errors = errors + 1;
    write(8'h20, 32'hDEAD_BEEF, 4'hF, 2); if (tmo || br !== 2'b10) begin errors = errors + 1; $display("  <-- expected SLVERR"); end
    expect_rd(8'h00, 32'h1111_1111); expect_rd(8'h04, 32'hAB22_2222); expect_rd(8'h08, 32'h3333_3333); expect_rd(8'h0C, 32'h4444_4444);
    if (errors == 0) $display("PASS: AW/W in any order, WSTRB and SLVERR all correct");
    else $display("FAIL: %0d checks wrong", errors);
    $finish;
  end
endmodule
""",
 quiz=[dict(q="May an AXI manager send W before AW?", options=["No, never", "Yes: the subordinate must accept either order", "Only on AXI3", "Only for bursts"], answer=1, explain="AW and W are independent channels; data may lead the address."),
       dict(q="What should a write to an address with no register return?", options=["OKAY", "EXOKAY", "SLVERR (or DECERR from the interconnect)", "No response"], answer=2, explain="An error response lets software see the mistake; no response would hang the manager.")]),
]
