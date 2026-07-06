import sys

class Validator:
    def __init__(self):
        self.horizontal_segs = []
        self.vertical_segs = []
        self.vias = []

    def parse_input(self, input_data):
        lines = [line.strip() for line in input_data.split('\n') if line.strip()]
        if not lines:
            return 0, 0, [], []
            
        header = lines[0].split()
        n, m = int(header[0]), int(header[1])
        
        cells = []
        idx = 1
        for _ in range(n):
            parts = lines[idx].split()
            cx, cy, cw, ch = int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3])
            cells.append((cx, cy, cw, ch))
            idx += 1
            
        def get_pin_coord(c_idx, side, pin):
            cx, cy, cw, ch = cells[c_idx]
            if side == 0: return (cx, cy + pin, 0)
            if side == 1: return (cx + cw, cy + pin, 0)
            if side == 2: return (cx + pin, cy, 1)
            if side == 3: return (cx + pin, cy + ch, 1)

        nets = []
        for i in range(m):
            parts = lines[idx].split()
            src = get_pin_coord(int(parts[0]), int(parts[1]), int(parts[2]))
            dst = get_pin_coord(int(parts[3]), int(parts[4]), int(parts[5]))
            nets.append((src, dst))
            idx += 1
            
        return n, m, cells, nets

    def add_and_check_path(self, path, net_idx):
        for i in range(len(path) - 1):
            p1, p2 = path[i], path[i+1]
            x1, y1, z1 = p1
            x2, y2, z2 = p2
            
            # Check Rule: Only ONE coordinate changes
            changes = (1 if x1 != x2 else 0) + (1 if y1 != y2 else 0) + (1 if z1 != z2 else 0)
            if changes != 1:
                return False, f"Net {net_idx}: Invalid move from {p1} to {p2} (Changes: {changes})"
            
            if z1 != z2:
                # It's a Via
                for vx, vy in self.vias:
                    if vx == x1 and vy == y1:
                        return False, f"Net {net_idx}: Via intersection at {x1},{y1}"
                # Check if via cuts existing wires on either layer
                for h_net, hz, hy, hx1, hx2 in self.horizontal_segs:
                    if hy == y1 and hx1 <= x1 <= hx2:
                        return False, f"Net {net_idx}: Via intersects horizontal net {h_net} at {x1},{y1},z={hz}"
                for v_net, vz, vx, vy1, vy2 in self.vertical_segs:
                    if vx == x1 and vy1 <= y1 <= vy2:
                        return False, f"Net {net_idx}: Via intersects vertical net {v_net} at {x1},{y1},z={vz}"
                self.vias.append((x1, y1))

            elif x1 != x2:
                # Horizontal Segment
                mn_x, mx_x = min(x1, x2), max(x1, x2)
                for h_net, hz, hy, hx1, hx2 in self.horizontal_segs:
                    if hz == z1 and hy == y1 and max(mn_x, hx1) <= min(mx_x, hx2):
                        return False, f"Net {net_idx}: Horizontal overlap with net {h_net} at y={y1},z={z1}"
                for v_net, vz, vx, vy1, vy2 in self.vertical_segs:
                    if vz == z1 and mn_x <= vx <= mx_x and vy1 <= y1 <= vy2:
                        return False, f"Net {net_idx}: Perpendicular crossing with net {v_net} at {vx},{y1},z={z1}"
                self.horizontal_segs.append((net_idx, z1, y1, mn_x, mx_x))

            elif y1 != y2:
                # Vertical Segment
                mn_y, mx_y = min(y1, y2), max(y1, y2)
                for v_net, vz, vx, vy1, vy2 in self.vertical_segs:
                    if vz == z1 and vx == x1 and max(mn_y, vy1) <= min(mx_y, vy2):
                        return False, f"Net {net_idx}: Vertical overlap with net {v_net} at x={x1},z={z1}"
                for h_net, hz, hy, hx1, hx2 in self.horizontal_segs:
                    if hz == z1 and mn_y <= hy <= mx_y and hx1 <= x1 <= hx2:
                        return False, f"Net {net_idx}: Perpendicular crossing with net {h_net} at {x1},{hy},z={z1}"
                self.vertical_segs.append((net_idx, z1, x1, mn_y, mx_y))
                
        return True, "Valid"

    def run_validation(self, input_file, output_file):
        with open(input_file, 'r') as f:
            in_data = f.read()
        with open(output_file, 'r') as f:
            out_data = f.read()
            
        n, m, cells, nets = self.parse_input(in_data)
        out_lines = [l.strip() for l in out_data.split('\n') if l.strip()]
        
        if len(out_lines) != m:
            print(f"❌ ERROR: Expected {m} paths, but output has {len(out_lines)} paths.")
            return False
            
        for i in range(m):
            expected_src, expected_dst = nets[i]
            
            # Parse output tuples
            raw_pts = out_lines[i].split()
            path = []
            for pt in raw_pts:
                clean_pt = pt.replace('(', '').replace(')', '')
                coords = tuple(map(int, clean_pt.split(',')))
                path.append(coords)
                
            if not path:
                print(f"❌ ERROR: Net {i} has an empty path.")
                return False
                
            if path[0] != expected_src:
                print(f"❌ ERROR: Net {i} starts at {path[0]}, but should start at {expected_src}.")
                return False
                
            if path[-1] != expected_dst:
                print(f"❌ ERROR: Net {i} ends at {path[-1]}, but should end at {expected_dst}.")
                return False
                
            is_valid, msg = self.add_and_check_path(path, i)
            if not is_valid:
                print(f"❌ ERROR: {msg}")
                return False

        print("✅ SUCCESS: The output perfectly matches all constraints. No intersections found! 🚀")
        return True

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python3 validator.py <input.txt> <output.txt>")
        sys.exit(1)
        
    val = Validator()
    val.run_validation(sys.argv[1], sys.argv[2])