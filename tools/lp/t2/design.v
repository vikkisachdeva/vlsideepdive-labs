// CPU: switchable. Counts and raises req when count hits 7.
module cpu (input wire clk, input wire rst_n, output reg [3:0] cnt, output wire req);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) cnt <= 0; else cnt <= cnt + 1;
  assign req = (cnt == 4'd7);
endmodule
// Always-on peripheral: counts requests. Its req input must read 0 while the CPU is off.
module aon_irq (input wire clk, input wire rst_n,
                input wire req,          // lp: off_value=0
                output reg [7:0] seen);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) seen <= 0; else if (req) seen <= seen + 1;
endmodule
// Power controller (always on)
module pmu (input wire clk, input wire rst_n, input wire sleep, output reg cpu_pwr_en, output reg cpu_iso);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin cpu_pwr_en <= 1; cpu_iso <= 0; end
    else if (sleep) begin cpu_iso <= 1; if (cpu_iso) cpu_pwr_en <= 0; end
    else begin cpu_pwr_en <= 1; if (cpu_pwr_en) cpu_iso <= 0; end
endmodule
module top (input wire clk, input wire rst_n, input wire sleep, output wire [7:0] seen);
  wire [3:0] cnt; wire req, cpu_pwr_en, cpu_iso;
  pmu     u_pmu (.clk(clk), .rst_n(rst_n), .sleep(sleep), .cpu_pwr_en(cpu_pwr_en), .cpu_iso(cpu_iso));
  cpu     u_cpu (.clk(clk), .rst_n(rst_n), .cnt(cnt), .req(req));
  aon_irq u_irq (.clk(clk), .rst_n(rst_n), .req(req), .seen(seen));
endmodule
