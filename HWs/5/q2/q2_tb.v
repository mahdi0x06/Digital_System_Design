
module q2_tb;

    reg clk, rst, start;
    wire ns_green, ns_yellow, ns_red;
    wire ew_green, ew_yellow, ew_red;

    // Instantiate DUT and override timing parameters for simulation (Test case 'i')
    // Using small boundary values to make simulation faster and readable
    q2 #(
        .GREEN_TIME(2),
        .YELLOW_TIME(1),
        .ALL_RED_TIME(1)
    ) uut (
        .clk(clk), .rst(rst), .start(start),
        .ns_green(ns_green), .ns_yellow(ns_yellow), .ns_red(ns_red),
        .ew_green(ew_green), .ew_yellow(ew_yellow), .ew_red(ew_red)
    );

    // Clock generator (8ns period)
    always #4 clk = ~clk;

    // These run on every negative edge to check for invalid logic states
    always @(negedge clk) begin
        // Check if both green lights are on at the same time
        if (ns_green && ew_green) begin
            $display("CRITICAL ERROR: Both NS and EW are GREEN at time %0t!", $time);
        end

        // Check if more than one light is active in a single direction
        if ((ns_green + ns_yellow + ns_red > 1) || 
            (ew_green + ew_yellow + ew_red > 1)) begin
            $display("CRITICAL ERROR: Multiple lights ON in a single path at time %0t!", $time);
        end
    end


    initial begin
        // VCD dumping for GTKWave output
        $dumpfile("q2_wave.vcd");
        $dumpvars();

        $display("------------------------------------------------------------------");
        $display("Starting Traffic Light FSM Simulation");
        $display("Parameters Overridden: GREEN=2, YELLOW=1, ALL_RED=1");
        $display("------------------------------------------------------------------");
        $monitor("Time=%3t | start=%b | NS(G,Y,R)=%b,%b,%b | EW(G,Y,R)=%b,%b,%b", 
                    $time, start, ns_green, ns_yellow, ns_red, ew_green, ew_yellow, ew_red);

        // (a) Circuit reset test
        // Apply reset and keep start=0
        clk = 0; 
        rst = 1; 
        start = 0;
        #20;
        
        // (b) Remaining in safe state when start = 0
        rst = 0;
        $display(">> Reset released, start=0. System should stay in SAFE state (All RED).");
        #20; 

        // (c) Start the cycle after start = 1
        start = 1;
        $display(">> start=1 applied. Cycle begins.");
        
        // (d) Green -> Yellow -> Red transitions
        // (e) North-South -> East-West transitions
        // (f) East-West -> North-South transitions
        // One full cycle takes: (2+1+1+2+1+1) = 8 clocks (80ns).
        // We will run it for two full cycles (160ns) to prove it repeats correctly.

        #160;

        $display("------------------------------------------------------------------");
        $display("Simulation finished successfully.");
        $finish;
    end

endmodule