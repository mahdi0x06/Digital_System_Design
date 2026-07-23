module sequential_circuit(
    input clk,
    input in,
    output out
);
    reg mode;
    
    always @(posedge clk) begin
        mode <= in;
    end
    
    wire async_rst;
    assign async_rst = mode ? ~in : in;
    
    reg q;
    
    always @(posedge clk or posedge async_rst) begin
        if (async_rst)
            q <= 1'b0;
        else
            q <= 1'b1;
    end
    
    assign out = mode ? ~q : q;
    
endmodule

module tb_sequential_circuit;
    reg clk;
    reg in;
    wire out;

    sequential_circuit uut(
        .clk(clk),
        .in(in),
        .out(out)
    );

    initial begin
        $dumpfile("waveform.vcd");
        $dumpvars(0, tb_sequential_circuit);
        clk = 0;
        forever #5 clk = ~clk;
    end

    initial begin
        in = 0;
        #12;
        in = 1; #4; in = 0;
        #16;
        in = 1; #4; in = 0;
        #26;
        in = 1; #4; in = 0;
        
        #20;
        @(posedge clk);
        #1;
        in = 1;
        #11;
        in = 0; #4; in = 1;
        #16;
        in = 0; #4; in = 1;
        
        #30;
        $finish;
    end
endmodule