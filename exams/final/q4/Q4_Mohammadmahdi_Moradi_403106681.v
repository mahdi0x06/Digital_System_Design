module tb_X_unit;

        // مسیری با شروع از SA پیدا میکنیم که همه یال ها را حداقل یک بار ببیند:

        // A=0: SA -> SA
        // A=1: SA -> SB
        // A=1: SB -> SC
        // A=1: SC -> SE
        // A=1: SE -> SC
        // A=0: SC -> SD
        // A=0: SD -> SE
        // A=0: SE -> SF
        // A=1: SF -> SF
        // A=0: SF -> SA
        // A=1: SA -> SB
        // A=0: SB -> SD
        // A=1: SD -> SF

        reg A;
        reg CLK;
        reg RESET;
        wire U;
        wire V;

        // اینجا اینستنس میگیریم
        X_unit uut (
            .A(A), 
            .CLK(CLK), 
            .RESET(RESET), 
            .U(U), 
            .V(V)
        );

        // اینجا هم که کلاک رو درست میکنیم
        initial begin
            CLK = 0;
            forever #5 CLK = ~CLK; 
        end

        // اعمال سناریوی تست برای پوشش تمام یال‌ها
        initial begin
            // اعمال ریست آسنکرون
            A = 0;
            RESET = 1; 
            #2;
            RESET = 0;
            #8;
            
            // اینجا هم که همون مسیری که اول توضیح دادم رو پیش میریم
            //تا تمامی یال ها را حداقل یکبار دیده باشیم
            A = 0; #10; //  SA -> SA
            A = 1; #10; //  SA -> SB
            A = 1; #10; //  SB -> SC
            A = 1; #10; //  SC -> SE
            A = 1; #10; //  SE -> SC
            A = 0; #10; //  SC -> SD
            A = 0; #10; //  SD -> SE
            A = 0; #10; //  SE -> SF
            A = 1; #10; //  SF -> SF
            A = 0; #10; //  SF -> SA        
            A = 1; #10; //  SA -> SB
            A = 0; #10; //  SB -> SD
            A = 1; #10; //  SD -> SF

            #15;
            $stop;
        end

        // اینجا هم برای اطمینان میاییم مقادیر ورودی و خروجی را مانیتور میکنیم
        initial begin
            $monitor("Time = %0t | RESET = %b | A = %b | Outputs: U = %b, V = %b", 
                    $time, RESET, A, U, V);
        end

    endmodule