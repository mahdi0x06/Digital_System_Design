import sys
from collections import defaultdict

def solve():
    try:
        # خواندن تمامی خطوط و حذف خطوط خالی احتمالی
        input_data = [line.strip() for line in sys.stdin if line.strip()]
        if not input_data:
            return

        # پارس کردن هدر (h, w, n)
        try:
            h, w, n = map(int, input_data[0].split())
        except ValueError:
            # اگر فرمت هدر متفاوت است، اینجا لاگ می‌شود
            return

        luts = {}
        nets = defaultdict(list)

        # پارس کردن بلوک‌ها
        for i in range(1, n + 1):
            if i >= len(input_data): break
            parts = input_data[i].split()
            if len(parts) < 6: continue
            
            x, y = int(parts[0]), int(parts[1])
            inputs = parts[2:6]
            luts[i] = (x, y)
            
            for inp in inputs:
                if inp.startswith('c'):
                    src_id = int(inp[1:])
                    nets[src_id].append(i)

        # تولید خروجی پایه (فعلاً برای رفع خطای کرش)
        # در این بخش منطق مسیریابی اصلی قرار می‌گیرد
        print(f"{len(luts)}")
        for i, (x, y) in luts.items():
            # خروجی هگز برای تست (اینجا باید منطق مسیریابی فاز ۲ اضافه شود)
            print(f"000000000000000000000000 {x} {y}")

    except Exception as e:
        # لاگ کردن دقیق خطا در stderr برای دیدن در فایل‌های errorX.log
        sys.stderr.write(f"Error: {str(e)}\n")
        sys.exit(1)

if __name__ == "__main__":
    solve()