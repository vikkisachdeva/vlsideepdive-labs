module blk(input clk, input rst, output reg [3:0] cnt, output y);
  always @(posedge clk) if (rst) cnt <= 0; else cnt <= cnt + 1;
  assign y = cnt[0];
endmodule
module rx(input a, output reg seen);
  initial seen = 0;
  always @(a) seen = a;
endmodule
module top(input clk, input rst, input on, output [3:0] c, output s);
  wire y, y__raw;
  blk u_b(.clk(clk), .rst(rst), .cnt(c), .y(y__raw));
  assign y = on ? y__raw : 1'bx;
  rx u_r(.a(y), .seen(s));
  always @(negedge on) begin force u_b.cnt = 4'bx; end
  always @(posedge on) begin release u_b.cnt; end
  reg [3:0] sh;
  task save; sh = u_b.cnt; endtask
  task restore; u_b.cnt = sh; endtask
endmodule
module tb;
  reg clk=0, rst=1, on=1; wire [3:0] c; wire s;
  top dut(clk,rst,on,c,s);
  always #5 clk=~clk;
  initial begin
    $dumpfile("w.vcd"); $dumpvars(0,tb);
    #12 rst=0; #40 $display("before %0d s=%b", c, s); dut.save;
    on=0; #20 $display("off %b s=%b", c, s);
    on=1; #1 $display("on-released %b", c); #20 $display("later %b", c);
    dut.restore; #1 $display("restored %0d", c); #20 $display("run %0d", c);
    $finish;
  end
endmodule
