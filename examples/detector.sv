module detector(input logic clk, rst, input logic [11:0] sample, output logic detected);
  always_ff @(posedge clk)
    if (rst) detected <= 0;
    else detected <= sample >= 12'd2000;
endmodule
