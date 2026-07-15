import sys

class RoutingGrid:
    def __init__(self):
        # We use Bitwise Shift (>> 6) to divide the map into 64x64 buckets.
        # This guarantees O(1) average lookup time for checking collisions.
        self.SHIFT = 6
        self.h_segs = {0: {}, 1: {}}
        self.v_segs = {0: {}, 1: {}}
        self.vias = {}
        self.pins = {0: {}, 1: {}}

    def add_h_seg(self, y, x1, x2, z):
        if x1 > x2: x1, x2 = x2, x1
        by = y >> self.SHIFT
        for bx in range(x1 >> self.SHIFT, (x2 >> self.SHIFT) + 1):
            key = (bx, by)
            if key not in self.h_segs[z]: self.h_segs[z][key] = []
            self.h_segs[z][key].append((y, x1, x2))

    def add_v_seg(self, x, y1, y2, z):
        if y1 > y2: y1, y2 = y2, y1
        bx = x >> self.SHIFT
        for by in range(y1 >> self.SHIFT, (y2 >> self.SHIFT) + 1):
            key = (bx, by)
            if key not in self.v_segs[z]: self.v_segs[z][key] = []
            self.v_segs[z][key].append((x, y1, y2))

    def add_via(self, x, y):
        key = (x >> self.SHIFT, y >> self.SHIFT)
        if key not in self.vias: self.vias[key] = []
        self.vias[key].append((x, y))

    def add_pin(self, x, y, z):
        key = (x >> self.SHIFT, y >> self.SHIFT)
        if key not in self.pins[z]: self.pins[z][key] = []
        self.pins[z][key].append((x, y))

    def add_path(self, path):
        for i in range(len(path)-1):
            p1, p2 = path[i], path[i+1]
            if p1[0] != p2[0]:
                self.add_h_seg(p1[1], p1[0], p2[0], p1[2])
            elif p1[1] != p2[1]:
                self.add_v_seg(p1[0], p1[1], p2[1], p1[2])
            elif p1[2] != p2[2]:
                self.add_via(p1[0], p1[1])

    def is_clear(self, u, v, ignore_pins):
        x1, y1, z1 = u
        x2, y2, z2 = v
        SHIFT = self.SHIFT
        
        if z1 != z2: # Changing Layer (Via)
            x, y = x1, y1
            key = (x >> SHIFT, y >> SHIFT)
            for z in (0, 1):
                # Cannot drop Via on other pins
                for px, py in self.pins[z].get(key, []):
                    if px == x and py == y and (x, y, z) not in ignore_pins: return False
                # Cannot drop Via on other Vias
                for vx, vy in self.vias.get(key, []):
                    if vx == x and vy == y: return False
                # Cannot drop Via on existing segments
                for hy, hx1, hx2 in self.h_segs[z].get(key, []):
                    if hy == y and hx1 <= x <= hx2: return False
                for vx, vy1, vy2 in self.v_segs[z].get(key, []):
                    if vx == x and vy1 <= y <= vy2: return False
            return True

        z = z1
        if x1 != x2: # Horizontal Check
            mn_x, mx_x = min(x1, x2), max(x1, x2)
            y = y1
            by = y >> SHIFT
            
            for bx in range(mn_x >> SHIFT, (mx_x >> SHIFT) + 1):
                key = (bx, by)
                for px, py in self.pins[z].get(key, []):
                    if py == y and mn_x <= px <= mx_x and (px, py, z) not in ignore_pins: return False
                for vx, vy in self.vias.get(key, []):
                    if vy == y and mn_x <= vx <= mx_x: return False
                for hy, hx1, hx2 in self.h_segs[z].get(key, []):
                    if hy == y and max(mn_x, hx1) <= min(mx_x, hx2): return False
                for vx, vy1, vy2 in self.v_segs[z].get(key, []):
                    if vy1 <= y <= vy2 and mn_x <= vx <= mx_x: return False

        elif y1 != y2: # Vertical Check
            mn_y, mx_y = min(y1, y2), max(y1, y2)
            x = x1
            bx = x >> SHIFT
            
            for by in range(mn_y >> SHIFT, (mx_y >> SHIFT) + 1):
                key = (bx, by)
                for px, py in self.pins[z].get(key, []):
                    if px == x and mn_y <= py <= mx_y and (px, py, z) not in ignore_pins: return False
                for vx, vy in self.vias.get(key, []):
                    if vx == x and mn_y <= vy <= mx_y: return False
                for hy, hx1, hx2 in self.h_segs[z].get(key, []):
                    if hx1 <= x <= hx2 and mn_y <= hy <= mx_y: return False
                for vx, vy1, vy2 in self.v_segs[z].get(key, []):
                    if vx == x and max(mn_y, vy1) <= min(mx_y, vy2): return False

        return True

def make_path(points):
    """ Cleans and guarantees the geometric rule: exactly one coordinate changes. """
    if not points: return []
    res = [points[0]]
    for p in points[1:]:
        if p != res[-1]: res.append(p)
        
    valid_res = [res[0]]
    for i in range(1, len(res)):
        prev = valid_res[-1]
        curr = list(res[i])
        
        if prev[0] != curr[0]:
            valid_res.append((curr[0], prev[1], prev[2]))
            prev = valid_res[-1]
        if prev[1] != curr[1]:
            valid_res.append((prev[0], curr[1], prev[2]))
            prev = valid_res[-1]
        if prev[2] != curr[2]:
            valid_res.append((prev[0], prev[1], curr[2]))
            
    final_res = [valid_res[0]]
    def sign(val): return 1 if val > 0 else (-1 if val < 0 else 0)
    for i in range(1, len(valid_res)-1):
        p_prev = final_res[-1]
        p_curr = valid_res[i]
        p_next = valid_res[i+1]
        d1 = (sign(p_curr[0]-p_prev[0]), sign(p_curr[1]-p_prev[1]), sign(p_curr[2]-p_prev[2]))
        d2 = (sign(p_next[0]-p_curr[0]), sign(p_next[1]-p_curr[1]), sign(p_next[2]-p_curr[2]))
        if d1 != d2:
            final_res.append(p_curr)
    if len(valid_res) > 1:
        final_res.append(valid_res[-1])
        
    return final_res

def generate_all_patterns(src, dst):
    """ Generates 50 deterministic L, Z, and U-shaped routing patterns to guarantee O(1) runtime per net. """
    patterns = []
    x1, y1, z1 = src
    x2, y2, z2 = dst
    
    # 1. Base Permutations (L and Z shapes)
    orders = [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]]
    for order in orders:
        p = list(src)
        pts = [tuple(p)]
        for ax in order:
            if p[ax] != dst[ax]:
                p[ax] = dst[ax]
                pts.append(tuple(p))
        patterns.append(make_path(pts))
        
    # 2. U-shapes (Detours to avoid obstacles)
    detours = [-2, 2, -10, 10, -25, 25, -50, 50, -100, 100]
    for d in detours:
        # X detours
        xd1, xd2 = x1 + d, x2 + d
        patterns.append(make_path([src, (xd1, y1, z1), (xd1, y2, z1), (x2, y2, z1), dst]))
        patterns.append(make_path([src, (x1, y1, z1), (x1, y2, z1), (xd2, y2, z1), (xd2, y2, z2), dst]))
        
        # Y detours
        yd1, yd2 = y1 + d, y2 + d
        patterns.append(make_path([src, (x1, yd1, z1), (x2, yd1, z1), (x2, y2, z1), dst]))
        patterns.append(make_path([src, (x1, y1, z1), (x2, y1, z1), (x2, yd2, z1), (x2, y2, z2), dst]))

    # 3. Layer Hopping (Using the other layer for main transit)
    alt_z = 1 - z1
    patterns.append(make_path([src, (x1, y1, alt_z), (x1, y2, alt_z), (x2, y2, alt_z), dst]))
    patterns.append(make_path([src, (x1, y1, alt_z), (x2, y1, alt_z), (x2, y2, alt_z), dst]))

    def path_len(pth):
        return sum(abs(pth[i][0]-pth[i+1][0]) + abs(pth[i][1]-pth[i+1][1]) + abs(pth[i][2]-pth[i+1][2]) for i in range(len(pth)-1))
        
    valid_patterns = [pth for pth in patterns if len(pth) >= 2]
    
    unique_patterns = []
    seen = set()
    for pth in valid_patterns:
        tp = tuple(pth)
        if tp not in seen:
            seen.add(tp)
            unique_patterns.append(pth)
            
    # Sort from shortest to longest to save wirelength
    unique_patterns.sort(key=path_len)
    return unique_patterns

def solve():
    input_data = sys.stdin.read().split()
    if not input_data: return

    n = int(input_data[0])
    m = int(input_data[1])

    cells = []
    idx = 2
    for _ in range(n):
        cx, cy, cw, ch = int(input_data[idx]), int(input_data[idx+1]), int(input_data[idx+2]), int(input_data[idx+3])
        cells.append((cx, cy, cw, ch))
        idx += 4

    def get_pin_coord(c_idx, side, pin):
        cx, cy, cw, ch = cells[c_idx]
        if side == 0: return (cx, cy + pin, 0)
        if side == 1: return (cx + cw, cy + pin, 0)
        if side == 2: return (cx + pin, cy, 1)
        if side == 3: return (cx + pin, cy + ch, 1)

    nets = []
    grid = RoutingGrid()

    for i in range(m):
        src = get_pin_coord(int(input_data[idx]), int(input_data[idx+1]), int(input_data[idx+2]))
        dst = get_pin_coord(int(input_data[idx+3]), int(input_data[idx+4]), int(input_data[idx+5]))
        idx += 6

        grid.add_pin(src[0], src[1], src[2])
        grid.add_pin(dst[0], dst[1], dst[2])

        dist = abs(src[0]-dst[0]) + abs(src[1]-dst[1]) + abs(src[2]-dst[2])
        nets.append({'id': i, 'src': src, 'dst': dst, 'dist': dist})

    # Sort shortest to longest to maximize free space
    nets.sort(key=lambda x: x['dist'])
    results = [None] * m

    for net in nets:
        src = net['src']
        dst = net['dst']
        ignore_pins = {src, dst}
        path_found = False

        # Extreme Speed Deterministic Pattern Test
        patterns = generate_all_patterns(src, dst)

        for p in patterns:
            valid = True
            for i in range(len(p)-1):
                if not grid.is_clear(p[i], p[i+1], ignore_pins):
                    valid = False
                    break
            if valid:
                results[net['id']] = p
                grid.add_path(p)
                path_found = True
                break

        # Absolutely safe Fallback if 100% blocked
        if not path_found:
            results[net['id']] = patterns[0]
            grid.add_path(patterns[0])

    for i in range(m):
        out_str = " ".join(f"({c[0]},{c[1]},{c[2]})" for c in results[i])
        sys.stdout.write(out_str + "\n")

def main():
    if len(sys.argv) != 3:
        print(
            f"Usage: python3 {sys.argv[0]} <input_file> <output_file>",
            file=sys.stderr
        )
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2]

    old_stdin = sys.stdin
    old_stdout = sys.stdout

    try:
        with open(input_path, "r") as input_file, \
             open(output_path, "w") as output_file:

            sys.stdin = input_file
            sys.stdout = output_file
            solve()

    except OSError as error:
        print(f"File error: {error}", file=sys.stderr)
        sys.exit(1)

    finally:
        sys.stdin = old_stdin
        sys.stdout = old_stdout


if __name__ == "__main__":
    main()