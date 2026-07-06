// 1. D Flip-Flop Module
module dff_en_clr (
    input clk, 
    input rst_n,    // asynchronous active-low reset
    input sync_clr, // synchronous clear
    input en,       // enable
    input d,        // data input
    output reg q
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) 
            q <= 1'b0;
        else if (sync_clr) 
            q <= 1'b0;
        else if (en) 
            q <= d;
    end
endmodule

// 2. Structural Datapath (CRC-8-ATM)
module crc_datapath (
    input clk, rst_n, sync_clr, en_shift, data_in,
    output [7:0] crc_value
);
    wire [7:0] next_crc;
    wire feedback;

    // Feedback equation
    assign feedback = data_in ^ crc_value[7];

    // Next state equations based on polynomial
    assign next_crc[7] = crc_value[6];
    assign next_crc[6] = crc_value[5];
    assign next_crc[5] = crc_value[4];
    assign next_crc[4] = crc_value[3];
    assign next_crc[3] = crc_value[2];
    assign next_crc[2] = crc_value[1] ^ feedback;
    assign next_crc[1] = crc_value[0] ^ feedback;
    assign next_crc[0] = feedback;

    // Instantiating 8 D-Flip-Flops structurally
    dff_en_clr dff0(.clk(clk), .rst_n(rst_n), .sync_clr(sync_clr), .en(en_shift), .d(next_crc[0]), .q(crc_value[0]));
    dff_en_clr dff1(.clk(clk), .rst_n(rst_n), .sync_clr(sync_clr), .en(en_shift), .d(next_crc[1]), .q(crc_value[1]));
    dff_en_clr dff2(.clk(clk), .rst_n(rst_n), .sync_clr(sync_clr), .en(en_shift), .d(next_crc[2]), .q(crc_value[2]));
    dff_en_clr dff3(.clk(clk), .rst_n(rst_n), .sync_clr(sync_clr), .en(en_shift), .d(next_crc[3]), .q(crc_value[3]));
    dff_en_clr dff4(.clk(clk), .rst_n(rst_n), .sync_clr(sync_clr), .en(en_shift), .d(next_crc[4]), .q(crc_value[4]));
    dff_en_clr dff5(.clk(clk), .rst_n(rst_n), .sync_clr(sync_clr), .en(en_shift), .d(next_crc[5]), .q(crc_value[5]));
    dff_en_clr dff6(.clk(clk), .rst_n(rst_n), .sync_clr(sync_clr), .en(en_shift), .d(next_crc[6]), .q(crc_value[6]));
    dff_en_clr dff7(.clk(clk), .rst_n(rst_n), .sync_clr(sync_clr), .en(en_shift), .d(next_crc[7]), .q(crc_value[7]));
endmodule

// 3. Behavioral Controller FSM
module crc_controller (
    input clk, rst_n, start,
    input [15:0] msg_length,
    output reg en_shift, sync_clr, valid
);
    parameter IDLE  = 2'd0,
              CLEAR = 2'd1,
              SHIFT = 2'd2,
              DONE  = 2'd3;

    reg [1:0] state, next_state;
    reg [15:0] bit_count;

    // State register and counter
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= IDLE;
            bit_count <= 16'd0;
        end else begin
            state <= next_state;
            if (state == CLEAR) 
                bit_count <= 16'd0;
            else if (state == SHIFT) 
                bit_count <= bit_count + 16'd1;
        end
    end

    // Next state and output logic
    always @(*) begin
        // Default values
        en_shift = 1'b0;
        sync_clr = 1'b0;
        valid    = 1'b0;
        next_state = state;

        case (state)
            IDLE: begin
                if (start) 
                    next_state = CLEAR;
                // If start comes in other states, it's ignored automatically! (Policy rule 8)
            end
            
            CLEAR: begin
                sync_clr = 1'b1;
                // Rule 9: If length is 0, skip processing
                if (msg_length == 16'd0)
                    next_state = DONE;
                else
                    next_state = SHIFT;
            end
            
            SHIFT: begin
                en_shift = 1'b1;
                // Stop when bit_count reaches msg_length - 1
                if (bit_count == msg_length - 16'd1)
                    next_state = DONE;
            end
            
            DONE: begin
                valid = 1'b1;
                next_state = IDLE;
            end
            
            default: next_state = IDLE;
        endcase
    end
endmodule

// 4. Top Level Module
module q4 (
    input clk, rst_n, start, data_in,
    input [15:0] msg_length,
    output [7:0] crc_out,
    output valid
);
    wire en_shift, sync_clr;

    // Instantiate datapath
    crc_datapath dp (
        .clk(clk), .rst_n(rst_n), .sync_clr(sync_clr), 
        .en_shift(en_shift), .data_in(data_in), .crc_value(crc_out)
    );

    // Instantiate controller
    crc_controller ctrl (
        .clk(clk), .rst_n(rst_n), .start(start), 
        .msg_length(msg_length), 
        .en_shift(en_shift), .sync_clr(sync_clr), .valid(valid)
    );
endmodule