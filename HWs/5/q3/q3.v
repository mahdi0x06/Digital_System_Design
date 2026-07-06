module q3 #(
    // parameters defined before ports
    parameter DATA_WIDTH = 8,
    parameter FIFO_DEPTH = 16,
    parameter ADDR_WIDTH = 4
) (
    input clk, rst, wr_en, rd_en,
    input [DATA_WIDTH - 1:0] din,
    output reg [DATA_WIDTH - 1:0] dout,
    output full, empty
);

    // circular buffer memory
    reg [DATA_WIDTH - 1:0] mem [0:FIFO_DEPTH - 1];

    // pointers and element counter
    reg [ADDR_WIDTH - 1:0] wr_ptr;
    reg [ADDR_WIDTH - 1:0] rd_ptr;
    reg [ADDR_WIDTH:0] count; 

    // check full and empty states
    assign empty = (count == 0);
    assign full  = (count == FIFO_DEPTH);

    // valid flags to prevent overflow/underflow
    wire valid_write = wr_en && !full;
    wire valid_read  = rd_en && !empty;

    // synchronous fifo logic
    always @(posedge clk) begin
        if (rst) begin
            // reset all pointers and data
            wr_ptr <= 0;
            rd_ptr <= 0;
            count <= 0;
            dout <= 0;
        end
        else begin
            // handle writing
            if (valid_write) begin
                mem[wr_ptr] <= din;
                wr_ptr <= wr_ptr + 1;
            end

            // handle reading
            if (valid_read) begin
                dout <= mem[rd_ptr];
                rd_ptr <= rd_ptr + 1;
            end

            // update counter based on operations
            if (valid_write && !valid_read) begin
                count <= count + 1;
            end
            else if (!valid_write && valid_read) begin
                count <= count - 1;
            end
            // if both happen, count stays the same
        end
    end

endmodule