module q1 (
    input signed [14:0] Ar, Ai, Br, Bi,
    input conj, clk, rst,
    output signed [30:0] Yr, Yi
);
    // Internal registers for inputs
    reg signed [14:0] R_Ar, R_Ai, R_Br, R_Bi;
    reg R_conj;
    
    // Internal registers for outputs
    reg signed [30:0] R_Yr, R_Yi;

    // Connect internal output registers to output ports
    assign Yr = R_Yr;
    assign Yi = R_Yi;

    // Synchronous block for registering inputs and calculating outputs
    always @(posedge clk) begin
        if (rst) begin
            // Reset all input registers
            R_Ar <= 15'b0;
            R_Ai <= 15'b0;
            R_Br <= 15'b0;
            R_Bi <= 15'b0;
            R_conj <= 1'b0;
            
            // Reset all output registers
            R_Yr <= 31'b0;
            R_Yi <= 31'b0;
        end
        else begin
            // Store inputs in internal registers
            R_Ar <= Ar;
            R_Ai <= Ai;
            R_Br <= Br;
            R_Bi <= Bi;
            R_conj <= conj;
            
            // Calculate outputs based on previously stored register values
            if (R_conj == 1'b0) begin
                // Normal complex multiplication
                R_Yr <= (R_Ar * R_Br) - (R_Ai * R_Bi);
                R_Yi <= (R_Ar * R_Bi) + (R_Ai * R_Br);
            end else begin
                // Complex multiplication with conjugate of B
                R_Yr <= (R_Ar * R_Br) + (R_Ai * R_Bi);
                R_Yi <= (R_Ai * R_Br) - (R_Ar * R_Bi);
            end
        end
    end
    
endmodule