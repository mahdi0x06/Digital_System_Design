//مدل پایه برای محاسبات FFT که دوتا نقطه رو میگیره و ضرب مختلط با ضریب چرخش و جمع و تفریق انحام میده
module FFT_2 (A_real, A_imag, B_real, B_imag, W_real, W_imag, X_real, X_imag, Y_real, Y_imag);

    input signed [15:0] A_real, A_imag;
    input signed [15:0] B_real, B_imag;
    input signed [15:0] W_real, W_imag;
    output reg signed [15:0] X_real, X_imag;
    output reg signed [15:0] Y_real, Y_imag;
    reg signed [31:0] mul_r1, mul_r2, mul_i1, mul_i2;
    reg signed [15:0] B_W_real, B_W_imag;

    always @(*) begin
        mul_r1 = B_real * W_real;
        mul_r2 = B_imag * W_imag;
        mul_i1 = B_real * W_imag;
        mul_i2 = B_imag * W_real;

        B_W_real = (mul_r1 - mul_r2) >>> 12;
        B_W_imag = (mul_i1 + mul_i2) >>> 12;

        X_real = A_real + B_W_real;
        X_imag = A_imag + B_W_imag;
        
        Y_real = A_real - B_W_real;
        Y_imag = A_imag - B_W_imag;
    end

endmodule

//با استفاده از 16 تا نمونه از سیگنال و 32 تا از ماژول FFT_2 کل سیگنال رو از حوزه زمان به حوزه فرکانس تبدیل میکنه
module FFT_16 (
    input signed [15:0] in_real [0:15],
    input signed [15:0] in_imag [0:15],
    output signed [15:0] out_real [0:15],
    output signed [15:0] out_imag [0:15]
);

    wire signed [15:0] s1r[0:15], s1i[0:15];
    wire signed [15:0] s2r[0:15], s2i[0:15];
    wire signed [15:0] s3r[0:15], s3i[0:15];

    reg signed [15:0] w_real [0:7];
    reg signed [15:0] w_imag [0:7];

    initial begin
        w_real[0] =  16'sd4096; w_imag[0] =  16'sd0;
        w_real[1] =  16'sd3784; w_imag[1] = -16'sd1567;
        w_real[2] =  16'sd2896; w_imag[2] = -16'sd2896;
        w_real[3] =  16'sd1567; w_imag[3] = -16'sd3784;
        w_real[4] =  16'sd0;    w_imag[4] = -16'sd4096;
        w_real[5] = -16'sd1567; w_imag[5] = -16'sd3784;
        w_real[6] = -16'sd2896; w_imag[6] = -16'sd2896;
        w_real[7] = -16'sd3784; w_imag[7] = -16'sd1567;
    end

    FFT_2 b1_0 (in_real[0], in_imag[0], in_real[8], in_imag[8], w_real[0], w_imag[0], s1r[0], s1i[0], s1r[1], s1i[1]);
    FFT_2 b1_1 (in_real[4], in_imag[4], in_real[12], in_imag[12], w_real[0], w_imag[0], s1r[2], s1i[2], s1r[3], s1i[3]);
    FFT_2 b1_2 (in_real[2], in_imag[2], in_real[10], in_imag[10], w_real[0], w_imag[0], s1r[4], s1i[4], s1r[5], s1i[5]);
    FFT_2 b1_3 (in_real[6], in_imag[6], in_real[14], in_imag[14], w_real[0], w_imag[0], s1r[6], s1i[6], s1r[7], s1i[7]);
    FFT_2 b1_4 (in_real[1], in_imag[1], in_real[9], in_imag[9], w_real[0], w_imag[0], s1r[8], s1i[8], s1r[9], s1i[9]);
    FFT_2 b1_5 (in_real[5], in_imag[5], in_real[13], in_imag[13], w_real[0], w_imag[0], s1r[10], s1i[10], s1r[11], s1i[11]);
    FFT_2 b1_6 (in_real[3], in_imag[3], in_real[11], in_imag[11], w_real[0], w_imag[0], s1r[12], s1i[12], s1r[13], s1i[13]);
    FFT_2 b1_7 (in_real[7], in_imag[7], in_real[15], in_imag[15], w_real[0], w_imag[0], s1r[14], s1i[14], s1r[15], s1i[15]);

    FFT_2 b2_0 (s1r[0], s1i[0], s1r[2], s1i[2], w_real[0], w_imag[0], s2r[0], s2i[0], s2r[2], s2i[2]);
    FFT_2 b2_1 (s1r[1], s1i[1], s1r[3], s1i[3], w_real[4], w_imag[4], s2r[1], s2i[1], s2r[3], s2i[3]);
    FFT_2 b2_2 (s1r[4], s1i[4], s1r[6], s1i[6], w_real[0], w_imag[0], s2r[4], s2i[4], s2r[6], s2i[6]);
    FFT_2 b2_3 (s1r[5], s1i[5], s1r[7], s1i[7], w_real[4], w_imag[4], s2r[5], s2i[5], s2r[7], s2i[7]);
    FFT_2 b2_4 (s1r[8], s1i[8], s1r[10], s1i[10], w_real[0], w_imag[0], s2r[8], s2i[8], s2r[10], s2i[10]);
    FFT_2 b2_5 (s1r[9], s1i[9], s1r[11], s1i[11], w_real[4], w_imag[4], s2r[9], s2i[9], s2r[11], s2i[11]);
    FFT_2 b2_6 (s1r[12], s1i[12], s1r[14], s1i[14], w_real[0], w_imag[0], s2r[12], s2i[12], s2r[14], s2i[14]);
    FFT_2 b2_7 (s1r[13], s1i[13], s1r[15], s1i[15], w_real[4], w_imag[4], s2r[13], s2i[13], s2r[15], s2i[15]);

    FFT_2 b3_0 (s2r[0], s2i[0], s2r[4], s2i[4], w_real[0], w_imag[0], s3r[0], s3i[0], s3r[4], s3i[4]);
    FFT_2 b3_1 (s2r[1], s2i[1], s2r[5], s2i[5], w_real[2], w_imag[2], s3r[1], s3i[1], s3r[5], s3i[5]);
    FFT_2 b3_2 (s2r[2], s2i[2], s2r[6], s2i[6], w_real[4], w_imag[4], s3r[2], s3i[2], s3r[6], s3i[6]);
    FFT_2 b3_3 (s2r[3], s2i[3], s2r[7], s2i[7], w_real[6], w_imag[6], s3r[3], s3i[3], s3r[7], s3i[7]);
    FFT_2 b3_4 (s2r[8], s2i[8], s2r[12], s2i[12], w_real[0], w_imag[0], s3r[8], s3i[8], s3r[12], s3i[12]);
    FFT_2 b3_5 (s2r[9], s2i[9], s2r[13], s2i[13], w_real[2], w_imag[2], s3r[9], s3i[9], s3r[13], s3i[13]);
    FFT_2 b3_6 (s2r[10], s2i[10], s2r[14], s2i[14], w_real[4], w_imag[4], s3r[10], s3i[10], s3r[14], s3i[14]);
    FFT_2 b3_7 (s2r[11], s2i[11], s2r[15], s2i[15], w_real[6], w_imag[6], s3r[11], s3i[11], s3r[15], s3i[15]);

    FFT_2 b4_0 (s3r[0], s3i[0], s3r[8], s3i[8], w_real[0], w_imag[0], out_real[0], out_imag[0], out_real[8], out_imag[8]);
    FFT_2 b4_1 (s3r[1], s3i[1], s3r[9], s3i[9], w_real[1], w_imag[1], out_real[1], out_imag[1], out_real[9], out_imag[9]);
    FFT_2 b4_2 (s3r[2], s3i[2], s3r[10], s3i[10], w_real[2], w_imag[2], out_real[2], out_imag[2], out_real[10], out_imag[10]);
    FFT_2 b4_3 (s3r[3], s3i[3], s3r[11], s3i[11], w_real[3], w_imag[3], out_real[3], out_imag[3], out_real[11], out_imag[11]);
    FFT_2 b4_4 (s3r[4], s3i[4], s3r[12], s3i[12], w_real[4], w_imag[4], out_real[4], out_imag[4], out_real[12], out_imag[12]);
    FFT_2 b4_5 (s3r[5], s3i[5], s3r[13], s3i[13], w_real[5], w_imag[5], out_real[5], out_imag[5], out_real[13], out_imag[13]);
    FFT_2 b4_6 (s3r[6], s3i[6], s3r[14], s3i[14], w_real[6], w_imag[6], out_real[6], out_imag[6], out_real[14], out_imag[14]);
    FFT_2 b4_7 (s3r[7], s3i[7], s3r[15], s3i[15], w_real[7], w_imag[7], out_real[7], out_imag[7], out_real[15], out_imag[15]);

endmodule

module tb;
    reg signed [15:0] in_real [0:15];
    reg signed [15:0] in_imag [0:15];
    wire signed [15:0] out_real [0:15];
    wire signed [15:0] out_imag [0:15];

    FFT_16 uut (
        .in_real(in_real),
        .in_imag(in_imag),
        .out_real(out_real),
        .out_imag(out_imag)
    );

    integer i;
    initial begin
        $dumpvars();
        for(i = 0; i < 16; i = i + 1) begin
            in_imag[i] = 16'sd0;
        end

        in_real[0]  =  16'sd4096;
        in_real[1]  =  16'sd0;
        in_real[2]  = -16'sd4096;
        in_real[3]  =  16'sd0;
        in_real[4]  =  16'sd4096;
        in_real[5]  =  16'sd0;
        in_real[6]  = -16'sd4096;
        in_real[7]  =  16'sd0;
        in_real[8]  =  16'sd4096;
        in_real[9]  =  16'sd0;
        in_real[10] = -16'sd4096;
        in_real[11] =  16'sd0;
        in_real[12] =  16'sd4096;
        in_real[13] =  16'sd0;
        in_real[14] = -16'sd4096;
        in_real[15] =  16'sd0;
        
        #10;
        
        $display("--- FFT-16 Output for Cosine Wave (f=4) ---");
        for(i = 0; i < 16; i = i + 1) begin
            $display("Out[%0d] = %d + j*(%d)", i, out_real[i], out_imag[i]);
        end
        $finish;
    end
endmodule