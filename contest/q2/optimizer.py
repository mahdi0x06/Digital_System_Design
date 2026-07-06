import sys

def solve():
    # خواندن کل اطلاعات ورودی از استاندارد اینپوت در کسری از ثانیه
    input_data = sys.stdin.read().split()
    if not input_data:
        return
        
    n = int(input_data[0])
    m = int(input_data[1])
    
    cells = []
    idx = 2
    for i in range(n):
        cells.append([
            int(input_data[idx]),     # 0: x
            int(input_data[idx+1]),   # 1: y
            int(input_data[idx+2]),   # 2: w
            int(input_data[idx+3]),   # 3: h
            int(input_data[idx+4])    # 4: mov (1 = movable, 0 = fixed)
        ])
        idx += 5
        
    adj = [[] for _ in range(n)]
    for _ in range(m):
        u = int(input_data[idx])
        v = int(input_data[idx+1])
        adj[u].append(v)
        adj[v].append(u)
        idx += 2
        
    # پیدا کردن گره‌های متحرک برای بهینه‌سازی
    movable_indices = [i for i in range(n) if cells[i][4] == 1]
    
    # فاز اول: جایابی سراسری (Global Placement) با یافتن میانه
    # 15 بار تکرار برای رسیدن به نقطه تعادل سیستم
    for _ in range(15):
        for i in movable_indices:
            neighbors = adj[i]
            if not neighbors:
                continue
                
            xs = sorted(cells[j][0] for j in neighbors)
            ys = sorted(cells[j][1] for j in neighbors)
            
            # قرار دادن سلول در میانه (نقطه‌ای که فاصله منهتن مینیمم می‌شود)
            cells[i][0] = xs[len(xs) // 2]
            cells[i][1] = ys[len(ys) // 2]
            
    # فاز دوم: قانونی‌سازی (Legalization) و رفع روی هم افتادگی (Overlap)
    # استفاده از Spatial Hashing (بخش‌بندی گرید Y) برای سرعت فوق‌العاده
    y_bins = {}
    total_h = sum(c[3] for c in cells)
    bin_size = max(10, (total_h // max(1, n)) * 2)
    
    def add_to_bins(c_idx):
        c = cells[c_idx]
        y, h = c[1], c[3]
        min_b = y // bin_size
        max_b = (y + h) // bin_size
        for b in range(min_b, max_b + 1):
            if b not in y_bins:
                y_bins[b] = []
            y_bins[b].append(c_idx)

    # ابتدا تمامی سلول‌های ثابت در گریدها قرار می‌گیرند
    for i in range(n):
        if cells[i][4] == 0:
            add_to_bins(i)

    # سلول‌های متحرک را از چپ به راست و بالا به پایین مرتب می‌کنیم تا جاروب منظم باشد
    movable_indices.sort(key=lambda x: (cells[x][0], cells[x][1]))

    for idx in movable_indices:
        cx, cy, cw, ch = cells[idx][0], cells[idx][1], cells[idx][2], cells[idx][3]
        
        while True:
            overlap = False
            pushed_x = cx
            min_b = cy // bin_size
            max_b = (cy + ch) // bin_size
            
            seen = set()
            for b in range(min_b, max_b + 1):
                if b not in y_bins:
                    continue
                for o_idx in y_bins[b]:
                    if o_idx in seen:
                        continue
                    seen.add(o_idx)
                    
                    ox, oy, ow, oh = cells[o_idx][0], cells[o_idx][1], cells[o_idx][2], cells[o_idx][3]
                    
                    # شرط بررسی برخورد دو مستطیل
                    if not (cx >= ox + ow or cx + cw <= ox or cy >= oy + oh or cy + ch <= oy):
                        overlap = True
                        if ox + ow > pushed_x:
                            pushed_x = ox + ow
                            
            if not overlap:
                break
            cx = pushed_x  # سلول مزاحم پیدا شد؟ سلول فعلی را هُل بده جلوی آن و دوباره چک کن
            
        cells[idx][0] = cx
        add_to_bins(idx)

    # چاپ مختصات نهایی با همان ترتیبی که در ورودی داده شده بودند
    for c in cells:
        sys.stdout.write(f"{c[0]} {c[1]}\n")

if __name__ == "__main__":
    solve()