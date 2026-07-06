module q2 (
    input clk, rst, start,
    output ns_green, ns_yellow, ns_red, ew_green, ew_yellow, ew_red
);

    //parameters for state durations
    parameter GREEN_TIME   = 4;
    parameter YELLOW_TIME  = 2;
    parameter ALL_RED_TIME = 1;

    // Internal registers for state machine and light control
    reg [1:0] ns_ctrl, ew_ctrl;
    reg [2:0] state;
    reg [7:0] timer;
    
    // States for the FSM
    parameter S_SAFE   = 3'b000,
              S_NS_G   = 3'b001,
              S_NS_Y   = 3'b010,
              S_ALL_R1 = 3'b011,
              S_EW_G   = 3'b100,
              S_EW_Y   = 3'b101,
              S_ALL_R2 = 3'b110;

    // Instantiate North-South direction
    traffic_light ns_light (
        .light_state(ns_ctrl),
        .green(ns_green),
        .yellow(ns_yellow),
        .red(ns_red)
    );

    // Instantiatefor East-West direction
    traffic_light ew_light (
        .light_state(ew_ctrl),
        .green(ew_green),
        .yellow(ew_yellow),
        .red(ew_red)
    );

    // Synchronous FSM block handling state transitions and timing
    always @(posedge clk) begin
        if (rst) begin
            // Initialization: both directions must be red for safety
            state <= S_SAFE;
            ns_ctrl <= 2'b00;
            ew_ctrl <= 2'b00;
            timer <= 8'b1;
        end
        else if (!start) begin
            // System remains in safe state as long as start signal is low
            state <= S_SAFE;
            ns_ctrl <= 2'b00;
            ew_ctrl <= 2'b00;
            timer <= 8'd1;
        end
        else begin
            case(state) 
                S_SAFE: begin
                    // Transition from safe state to start the normal traffic cycle
                    state <= S_NS_G;
                    timer <= 8'd1;
                    ns_ctrl <= 2'b10;
                    ew_ctrl <= 2'b00;
                end

                S_NS_G: begin
                    // North-South gets green light, East-West stays red
                    ns_ctrl <= 2'b10;
                    ew_ctrl <= 2'b00;
                    if (timer >= GREEN_TIME) begin
                        state <= S_NS_Y;
                        timer <= 8'd1; // Reset timer for the next state
                    end else begin
                        timer <= timer + 1;
                    end
                end

                S_NS_Y: begin
                    // North-South transitions to yellow before turning red
                    ns_ctrl <= 2'b01;
                    ew_ctrl <= 2'b00;
                    if (timer >= YELLOW_TIME) begin
                        state <= S_ALL_R1;
                        timer <= 8'd1;
                    end else begin
                        timer <= timer + 1;
                    end
                end

                S_ALL_R1: begin
                    // Safety delay (All-Red) to ensure intersection is clear before EW turns green
                    ns_ctrl <= 2'b00;
                    ew_ctrl <= 2'b00;
                    if (timer >= ALL_RED_TIME) begin
                        state <= S_EW_G;
                        timer <= 8'd1;
                    end else begin
                        timer <= timer + 1;
                    end
                end

                S_EW_G: begin
                    // East-West gets green light, North-South stays red
                    ns_ctrl <= 2'b00;
                    ew_ctrl <= 2'b10;
                    if (timer >= GREEN_TIME) begin
                        state <= S_EW_Y;
                        timer <= 8'd1;
                    end else begin
                        timer <= timer + 1;
                    end
                end

                S_EW_Y: begin
                    // East-West transitions to yellow before turning red
                    ns_ctrl <= 2'b00;
                    ew_ctrl <= 2'b01;
                    if (timer >= YELLOW_TIME) begin
                        state <= S_ALL_R2;
                        timer <= 8'd1;
                    end else begin
                        timer <= timer + 1;
                    end
                end

                S_ALL_R2: begin
                    // Final safety delay (All-Red) before restarting the cycle from NS green
                    ns_ctrl <= 2'b00;
                    ew_ctrl <= 2'b00;
                    if (timer >= ALL_RED_TIME) begin
                        state <= S_NS_G;
                        timer <= 8'd1;
                    end else begin
                        timer <= timer + 1;
                    end
                end
                
                default: begin
                    // Fallback state for unintended behaviors
                    state <= S_SAFE;
                end
            endcase
        end
    end

endmodule


module traffic_light (
    input [1:0] light_state,
    output reg green, yellow, red
);

    always @(*) begin
        // Default values to prevent latch creation in combinational block
        green = 1'b0;
        yellow = 1'b0;
        red = 1'b0;

        // Decode the 2-bit control signal into individual light outputs
        case(light_state)
            2'b00: red = 1'b1;
            2'b01: yellow = 1'b1;
            2'b10: green = 1'b1;
            default: red = 1'b1; // Safe default
        endcase
    end
endmodule