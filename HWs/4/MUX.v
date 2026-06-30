//این ماژول توصیف رفتاری یک مولتی پلکسر دو به یک است که بخاطر نشان دادن اهمیت لیست حساسیت،سیگنال انتخاب ازش حذف شده تا مدار ما حافظه دار بشود. 
module MUX2 (I0, I1, sel, O);
    input [7:0] I0, I1;
    input sel;
    output reg [7:0] O;

    always @(I0, I1) begin
        if(sel == 1) 
            O = I1;
        else
            O = I0;
    end
endmodule

//این هم یک ماژول تست بنچ است که نشان میدهد ماژول مولتی پلسکر ما حافظه دارد و به صورت صحیح کار نمیکند.
module tb;
    reg [7:0] I0, I1;
    reg sel;
    wire [7:0] O;

    MUX2 mux2(I0, I1, sel, O);

    initial begin
        $dumpvars();
        $monitor("Time: %0t | sel: %b | I0: %d | I1: %d | O: %d", $time, sel, I0, I1, O);
        sel = 0;
        I0 = 10;
        I1 = 20; 
        #10 sel = 1; 
        #10 I0 = 11; 
        #10 I0 = 10; 
        #10 $finish;
    end
endmodule