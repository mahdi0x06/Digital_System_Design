
module q1_tb;

    // inputs
    reg signed [14:0] Ar, Ai, Br, Bi;
    reg conj, clk, rst;

    // outputs
    wire signed [30:0] Yr, Yi;

    // instantiate q1 module
    q1 uut (
        .Ar(Ar), .Ai(Ai), .Br(Br), .Bi(Bi),
        .conj(conj), .clk(clk), .rst(rst),
        .Yr(Yr), .Yi(Yi)
    );

    // clock generator
    always #5 clk = ~clk;

    initial begin
        // for gtkwave output
        $dumpfile("q1_wave.vcd");
        $dumpvars();

        // init values
        clk = 0;
        rst = 1;
        Ar = 0; Ai = 0; Br = 0; Bi = 0; conj = 0;

        $display("-------------------------------------------------------");
        $display("Test | conj | A(r,i) | B(r,i) | Expected | Actual Y(r,i)");
        $display("-------------------------------------------------------");

        // clear rst
        #20 rst = 0;

        // test a & c: positive numbers, normal mult
        @(negedge clk);
        Ar = 15'd2; Ai = 15'd3; Br = 15'd4; Bi = 15'd5; conj = 1'b0;
        @(posedge clk); @(posedge clk); #1; // wait 2 clocks for output
        $display(" a,c |  %b   | (%0d, %0d) | (%0d, %0d) | (-7, 22) | (%0d, %0d)", conj, Ar, Ai, Br, Bi, Yr, Yi);

        // test b: negative numbers
        @(negedge clk);
        Ar = -15'd2; Ai = -15'd3; Br = -15'd4; Bi = -15'd5; conj = 1'b0;
        @(posedge clk); @(posedge clk); #1;
        $display("  b  |  %b   | (%0d, %0d) | (%0d, %0d) | (-7, 22) | (%0d, %0d)", conj, Ar, Ai, Br, Bi, Yr, Yi);

        // test d: conjugate mode
        @(negedge clk);
        Ar = 15'd2; Ai = 15'd3; Br = 15'd4; Bi = 15'd5; conj = 1'b1;
        @(posedge clk); @(posedge clk); #1;
        $display("  d  |  %b   | (%0d, %0d) | (%0d, %0d) | (23, 2)  | (%0d, %0d)", conj, Ar, Ai, Br, Bi, Yr, Yi);

        // test e: zero inputs
        @(negedge clk);
        Ar = 15'd0; Ai = 15'd0; Br = 15'd10; Bi = 15'd20; conj = 1'b0;
        @(posedge clk); @(posedge clk); #1;
        $display("  e  |  %b   | (%0d, %0d) | (%0d, %0d) | (0, 0)   | (%0d, %0d)", conj, Ar, Ai, Br, Bi, Yr, Yi);

        // test f: boundary values (max and min of 15-bit signed)
        @(negedge clk);
        Ar = 15'sd16383; Ai = 15'sd16383;
        Br = 15'sd16383; Bi = -15'sd16384;
        conj = 1'b0;
        @(posedge clk); @(posedge clk); #1;
        $display("  f  |  %b   | boundary testing... Actual Y: (%0d, %0d)", conj, Yr, Yi);

        $display("-------------------------------------------------------");
        
        // end simulation
        #20 $finish;
    end

endmodule