module q3_tb;

    parameter DATA_WIDTH = 8;

    // inputs
    reg clk, rst, wr_en, rd_en;
    reg [DATA_WIDTH-1:0] din;

    // outputs
    wire [DATA_WIDTH-1:0] dout;
    wire full, empty;
    integer i;

    // instantiate fifo module
    q3 uut (
        .din(din), .clk(clk), .rst(rst), .wr_en(wr_en), .rd_en(rd_en),
        .dout(dout), .full(full), .empty(empty)
    );

    // clock generator (8ns period)
    always #4 clk = ~clk;

    initial begin
        // setup gtkwave output
        $dumpfile("q3_wave.vcd");
        $dumpvars();

        // initial values
        clk = 0; rst = 1; wr_en = 0; rd_en = 0; din = 0;

        $display("-------------------------------------------------------");
        
        // (a) synchronous reset
        @(negedge clk);
        rst = 0;
        $display("(a) Reset done. empty=%b, full=%b", empty, full);

        // (b) write sequential data
        @(negedge clk);
        wr_en = 1; din = 8'hA1; @(negedge clk);
        wr_en = 1; din = 8'hB2; @(negedge clk);
        wr_en = 1; din = 8'hC3; @(negedge clk);
        wr_en = 0;
        $display("(b) Wrote 3 items. empty=%b", empty);

        // (c) & (d) read data and check FIFO order
        @(negedge clk);
        rd_en = 1; @(negedge clk);
        $display("(c,d) Read 1st (Expected A1): %h", dout);
        @(negedge clk);
        $display("(c,d) Read 2nd (Expected B2): %h", dout);
        rd_en = 0;

        // (i) simultaneous read/write in normal state
        @(negedge clk);
        wr_en = 1; rd_en = 1; din = 8'hD4; @(negedge clk);
        $display("(i) Read/Write same time. Read (Expected C3): %h", dout);
        wr_en = 0; rd_en = 0;

        // (g) completely empty the queue
        @(negedge clk);
        rd_en = 1; @(negedge clk); // reads D4
        rd_en = 0; @(negedge clk);
        $display("(g) Emptied queue. empty=%b", empty);

        // (h) try reading from empty queue
        @(negedge clk);
        rd_en = 1; @(negedge clk);
        $display("(h) Read from empty. (output remains unchanged)");
        rd_en = 0;

        // (j) simultaneous read/write when empty
        @(negedge clk);
        wr_en = 1; rd_en = 1; din = 8'hE5; @(negedge clk);
        $display("(j) R/W on empty. empty=%b (Only write happened)", empty);
        wr_en = 0; rd_en = 0;

        // empty it again for next test
        @(negedge clk); rd_en = 1; @(negedge clk); rd_en = 0;

        // (e) fill the queue completely
        @(negedge clk);
        wr_en = 1;
        for (i = 0; i < 16; i = i + 1) begin
            din = i;
            @(negedge clk);
        end
        wr_en = 0;
        $display("(e) Filled queue completely. full=%b", full);

        // (f) try writing to full queue
        @(negedge clk);
        wr_en = 1; din = 8'hFF; @(negedge clk);
        wr_en = 0;
        $display("(f) Wrote to full queue. full=%b (Ignored FF)", full);

        // (k) simultaneous read/write when full
        @(negedge clk);
        wr_en = 1; rd_en = 1; din = 8'hEE; @(negedge clk);
        $display("(k) R/W on full. Read data: %h, full=%b (Only read happened)", dout, full);
        wr_en = 0; rd_en = 0;

        $display("-------------------------------------------------------");
        #20 $finish;
    end

endmodule