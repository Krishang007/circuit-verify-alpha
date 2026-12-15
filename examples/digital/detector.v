module detector(input wire clk, rst, input wire [11:0] sample, output reg detected);
  always @(posedge clk)
    if (rst) detected <= 0;
    else detected <= sample >= 12'd2000;
endmodule
