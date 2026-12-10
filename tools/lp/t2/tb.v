module tb;
  reg clk = 0, rst_n = 0, sleep = 0; wire [7:0] seen;
  top dut (.clk(clk), .rst_n(rst_n), .sleep(sleep), .seen(seen));
  always #5 clk = ~clk;
  initial begin
    $dumpfile("wave.vcd"); $dumpvars(0, tb);
    #12 rst_n = 1;
    #200 sleep = 1; #300;
    $display("seen = %0d", seen);
    if (seen === 8'd2) $display("PASS"); else $display("FAIL: seen should be 2 (the CPU slept after two requests)");
    $finish;
  end
endmodule
