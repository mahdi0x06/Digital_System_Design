`timescale 1ns / 1ps

module q4_tb;

    // Ports
    reg clk, rst_n, start, data_in;
    reg [15:0] msg_length;
    wire [7:0] crc_out;
    wire valid;

    // Test variables
    integer i;
    reg [7:0] test_msg_1 = 8'hA5;   // 8-bit message
    reg [15:0] test_msg_2 = 16'hABCD; // 16-bit message

    // ---------------------------------------------------------
    // (I) Pre-calculated behavioral function for expected value check
    // ---------------------------------------------------------
    function [7:0] calc_expected_crc;
        input [15:0] msg;
        input integer len;
        integer k;
        reg [7:0] crc;
        reg fb;
        begin
            crc = 8'h00;
            for (k = len-1; k >= 0; k = k - 1) begin
                fb = msg[k] ^ crc[7];
                crc[7] = crc[6];
                crc[6] = crc[5];
                crc[5] = crc[4];
                crc[4] = crc[3];
                crc[3] = crc[2];
                crc[2] = crc[1] ^ fb;
                crc[1] = crc[0] ^ fb;
                crc[0] = fb;
            end
            calc_expected_crc = crc;
        end
    endfunction

    // ---------------------------------------------------------
    // (E) Counter to verify 'valid' stays high for exactly one cycle
    // ---------------------------------------------------------
    integer valid_high_cycles = 0;
    always @(posedge clk) begin
        if (valid) valid_high_cycles = valid_high_cycles + 1;
    end

    // Instantiate Top Module
    q4 uut (
        .clk(clk), .rst_n(rst_n), .start(start), .data_in(data_in),
        .msg_length(msg_length), .crc_out(crc_out), .valid(valid)
    );

    // Clock generation (8ns period)
    always #4 clk = ~clk;

    initial begin
        $dumpfile("q4_wave.vcd");
        $dumpvars();

        // Initialization
        clk = 0; rst_n = 1; start = 0; data_in = 0; msg_length = 0;
        
        $display("==================================================");
        
        // (A) Asynchronous active-low reset
        #2; rst_n = 0; 
        #12; rst_n = 1; 
        
        // Sync with clock before starting stimulus
        @(negedge clk);
        $display("(A) Asynchronous Reset applied.");

        // =================================================
        // Message 1: 8-bit length
        // =================================================
        // (B) Start computation & (C) Process non-zero length msg
        msg_length = 16'd8;
        start = 1; 
        $display("(B, C) Started processing 8-bit message...");
        
        // Wait for FSM to move from IDLE to CLEAR
        @(negedge clk);
        start = 0; 
        
        // Wait for FSM to move from CLEAR to SHIFT
        @(negedge clk);
        
        // Now FSM is in SHIFT state. Send serial data (MSB-first) synchronized with clock
        for (i = 7; i >= 0; i = i - 1) begin
            data_in = test_msg_1[i];
            
            // (H) Send 'start' while busy (should be ignored by controller)
            if (i == 4) begin
                start = 1;
                $display("(H) Sent 'start' while busy (Controller must ignore it).");
            end else begin
                start = 0;
            end
            
            @(negedge clk);
        end

        // Wait for valid signal to go high
        wait(valid);
        
        // (I) Compare crc_out with expected value
        if (crc_out === calc_expected_crc(test_msg_1, 8))
            $display("(I) MATCH! CRC output (%h) matches expected value.", crc_out);
        else
            $display("(I) ERROR! CRC output mismatch.");

        // Wait for next negedge to verify valid went low
        @(negedge clk);
        
        // (E) Verify 'valid' was high for exactly one cycle
        if (valid_high_cycles == 1)
            $display("(E) SUCCESS: 'valid' signal was high for EXACTLY one cycle.");
        else
            $display("(E) ERROR: 'valid' was high for %0d cycles.", valid_high_cycles);
        valid_high_cycles = 0; // Reset counter for next tests

        // =================================================
        // Message 2: 16-bit length
        // =================================================
        // (F) Check readiness for next msg & (D) Process msg with different length
        $display("--------------------------------------------------");
        $display("(F, D) Circuit ready. Starting 16-bit message...");
        msg_length = 16'd16;
        start = 1; 
        
        @(negedge clk);
        start = 0; 
        
        @(negedge clk);
        
        for (i = 15; i >= 0; i = i - 1) begin
            data_in = test_msg_2[i];
            @(negedge clk);
        end
        
        wait(valid);
        if (crc_out === calc_expected_crc(test_msg_2, 16))
            $display("(I) MATCH! 16-bit CRC output (%h) matches expected value.", crc_out);
        
        @(negedge clk);
        valid_high_cycles = 0;

       // =================================================
        // Test zero-length message
        // =================================================
        // (G) Check msg_length = 0
        $display("--------------------------------------------------");
        $display("(G) Testing msg_length = 0...");
        msg_length = 16'd0;
        start = 1; 
        
        @(negedge clk);
        start = 0;
        
        // FSM should skip SHIFT and go straight to DONE
        wait(valid); 
        
        @(negedge clk); // <---- فقط همین یک خط رو اضافه کن! (صبر برای پایداری داده)
        
        if (crc_out === 8'h00)
            $display("(G) Correct! Output is 8'h00 for length 0.");
        else
            $display("(G) ERROR! Output should remain 00.");

        $display("==================================================");
        #20 $finish;
    end

endmodule