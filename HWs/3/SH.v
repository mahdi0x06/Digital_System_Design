//Sin و CLK رو میگیره و در هر کلاک Q رو یه بیت شیفت به راست میده
module Shift_Register (Sin, Clk, Q);
    input Sin, Clk;
    output [2:0]Q;

    DFF df0(Sin, Clk, Q[2]);
    DFF df1(Q[2], Clk, Q[1]);
    DFF df2(Q[1], Clk, Q[0]);
    
endmodule

//توصیف رفتاری فلیپ فلاپ D
module DFF(In, Clk, Out);
    input In, Clk;
    output Out;
    reg Out;

    always @(posedge Clk) begin
        Out <= #3 In;
    end
endmodule

//تست بنچ
module tb;
    wire [2:0]Q;
    reg Clk, Sin;

    Shift_Register SR(Sin, Clk, Q);

    always #7 begin
        Clk = ~Clk;
    end

    initial begin
        $dumpvars();
        $monitor("Time = %t | Clk = %b | Sin = %b | Output = %b", $time, Clk, Sin, Q);
        Sin = 0;
        Clk = 0;
        #5 Sin = 1;
        #5 Sin = 0;
        #8 Sin = 1;

        #22 $finish;
    end

endmodule