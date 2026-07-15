#!/usr/bin/env python3
"""Fast legalizer/placer for NEDA Problem 2 (Python 3.12, stdlib only)."""
from __future__ import annotations

import heapq
import math
import sys
import time
from collections import deque

TIME_BUDGET = 1.82
BUCKET = 32


def read_instance(data: bytes):
    a = list(map(int, data.split()))
    if len(a) < 2:
        return None
    n, m = a[0], a[1]
    x = [0] * n; y = [0] * n; w = [0] * n; h = [0] * n; mov = [0] * n
    p = 2
    for i in range(n):
        x[i], y[i], w[i], h[i], mov[i] = a[p:p+5]
        p += 5
    eu = [0] * m; ev = [0] * m
    real_m = 0
    for _ in range(m):
        u, v = a[p], a[p+1]; p += 2
        if 0 <= u < n and 0 <= v < n:
            eu[real_m] = u; ev[real_m] = v; real_m += 1
    if real_m != m:
        eu = eu[:real_m]; ev = ev[:real_m]; m = real_m
    return n, m, x, y, w, h, mov, eu, ev


class Grid:
    __slots__ = ('b', 'rect_x', 'rect_y', 'w', 'h', 'seen', 'stamp')
    def __init__(self, n, rect_x, rect_y, w, h):
        self.b = {}
        self.rect_x = rect_x; self.rect_y = rect_y; self.w = w; self.h = h
        self.seen = [0] * n
        self.stamp = 0

    @staticmethod
    def key(bx, by):
        return (bx << 32) ^ (by & 0xffffffff)

    def insert(self, i):
        x = self.rect_x[i]; y = self.rect_y[i]; w = self.w[i]; h = self.h[i]
        bx0 = x // BUCKET; bx1 = (x + w - 1) // BUCKET
        by0 = y // BUCKET; by1 = (y + h - 1) // BUCKET
        b = self.b
        for bx in range(bx0, bx1 + 1):
            base = bx << 32
            for by in range(by0, by1 + 1):
                k = base ^ (by & 0xffffffff)
                q = b.get(k)
                if q is None: b[k] = [i]
                else: q.append(i)

    def blockers(self, x, y, w, h):
        bx0 = x // BUCKET; bx1 = (x + w - 1) // BUCKET
        by0 = y // BUCKET; by1 = (y + h - 1) // BUCKET
        self.stamp += 1; stamp = self.stamp
        seen = self.seen; b = self.b
        rx = self.rect_x; ry = self.rect_y; rw = self.w; rh = self.h
        out = []
        x2 = x + w; y2 = y + h
        for bx in range(bx0, bx1 + 1):
            base = bx << 32
            for by in range(by0, by1 + 1):
                q = b.get(base ^ (by & 0xffffffff))
                if q:
                    for i in q:
                        if seen[i] == stamp: continue
                        seen[i] = stamp
                        ox = rx[i]; oy = ry[i]
                        if x < ox + rw[i] and x2 > ox and y < oy + rh[i] and y2 > oy:
                            out.append(i)
        return out


def graph_data(n, eu, ev):
    deg = [0] * n
    for u, v in zip(eu, ev):
        if u == v:
            deg[u] += 2
        else:
            deg[u] += 1; deg[v] += 1
    start = [0] * (n + 1)
    for i in range(n): start[i+1] = start[i] + deg[i]
    cur = start[:-1].copy(); adj = [0] * start[-1]
    for u, v in zip(eu, ev):
        adj[cur[u]] = v; cur[u] += 1
        adj[cur[v]] = u; cur[v] += 1
    return deg, start, adj


def compute_targets(n, x, y, mov, eu, ev, deg, deadline):
    # Jacobi barycentric smoothing; fixed cells are hard anchors.
    tx = x.copy(); ty = y.copy()
    fixed_count = n - sum(mov)
    iterations = 7 if n < 5000 else 4
    if fixed_count == 0:
        # No anchors: all equal targets deliberately lead to a compact legal packing.
        return [0] * n, [0] * n
    for _ in range(iterations):
        sx = [0] * n; sy = [0] * n; cnt = [0] * n
        for u, v in zip(eu, ev):
            sx[u] += tx[v]; sy[u] += ty[v]; cnt[u] += 1
            sx[v] += tx[u]; sy[v] += ty[u]; cnt[v] += 1
        nx = tx.copy(); ny = ty.copy()
        for i in range(n):
            if mov[i] and cnt[i]:
                # Mild inertia prevents excessive collapse onto one point.
                c = cnt[i]
                nx[i] = (sx[i] + tx[i]) // (c + 1)
                ny[i] = (sy[i] + ty[i]) // (c + 1)
        tx, ty = nx, ny
        if time.perf_counter() > deadline - 0.9:
            break
    return tx, ty


def bfs_order(n, mov, deg, start, adj):
    # Graph-local ordering improves shelf packing when no fixed anchors exist.
    remaining = [i for i in range(n) if mov[i]]
    remaining.sort(key=lambda i: (-deg[i], i))
    seen = bytearray(n); order = []
    for root in remaining:
        if seen[root]: continue
        seen[root] = 1
        q = deque([root])
        while q:
            u = q.popleft(); order.append(u)
            for k in range(start[u], start[u+1]):
                v = adj[k]
                if mov[v] and not seen[v]:
                    seen[v] = 1; q.append(v)
    return order


def compact_pack(order, x, y, w, h, base_y=0):
    area = sum(w[i] * h[i] for i in order)
    maxw = max((w[i] for i in order), default=1)
    width = max(maxw, int(math.isqrt(max(1, area)) * 1.15))
    cx = 0; cy = base_y; row_h = 0
    for i in order:
        if cx and cx + w[i] > width:
            cy += row_h; cx = 0; row_h = 0
        x[i] = cx; y[i] = cy
        cx += w[i]
        if h[i] > row_h: row_h = h[i]


def find_position(i, tx, ty, x, y, w, h, grid, limit):
    target_x = max(0, tx[i]); target_y = max(0, ty[i])
    heap = [(0, target_x, target_y)]
    visited = {(target_x, target_y)}
    tested = 0
    while heap and tested < limit:
        _, cx, cy = heapq.heappop(heap); tested += 1
        blocks = grid.blockers(cx, cy, w[i], h[i])
        if not blocks:
            return cx, cy
        # Boundary jumps are much faster than unit-by-unit spirals.
        for j in blocks[:10]:
            ox = x[j]; oy = y[j]; ox2 = ox + w[j]; oy2 = oy + h[j]
            cand = ((ox - w[i], cy), (ox2, cy), (cx, oy - h[i]), (cx, oy2),
                    (ox - w[i], oy - h[i]), (ox2, oy2),
                    (ox2, oy - h[i]), (ox - w[i], oy2))
            for nx, ny in cand:
                if nx < 0 or ny < 0: continue
                key = (nx, ny)
                if key in visited: continue
                visited.add(key)
                heapq.heappush(heap, (abs(nx-target_x)+abs(ny-target_y), nx, ny))
    return None


def wire_cost(x, y, eu, ev):
    total = 0
    for u, v in zip(eu, ev):
        total += abs(x[u] - x[v]) + abs(y[u] - y[v])
    return total


def place_once(base_x, base_y, w, h, mov, deg, fixed, movable_base,
               tx, ty, deadline):
    n = len(base_x)
    x = base_x.copy(); y = base_y.copy()
    grid = Grid(n, x, y, w, h)
    max_y = 0
    for i in fixed:
        grid.insert(i)
        yy = y[i] + h[i]
        if yy > max_y: max_y = yy

    movable = movable_base.copy()
    movable.sort(key=lambda i: (-deg[i], -(w[i] * h[i]), i))
    failed = []
    for idx, i in enumerate(movable):
        if time.perf_counter() > deadline - 0.035:
            failed.extend(movable[idx:]); break
        if n < 100:
            lim = 700
        elif n < 500:
            lim = 180 if deg[i] >= 4 else 90
        else:
            lim = 70 if deg[i] >= 4 else 35
        pos = find_position(i, tx, ty, x, y, w, h, grid, lim)
        if pos is None:
            failed.append(i)
        else:
            x[i], y[i] = pos
            grid.insert(i)
            yy = y[i] + h[i]
            if yy > max_y: max_y = yy

    if failed:
        failed.sort(key=lambda i: (-deg[i], -h[i], -w[i], i))
        compact_pack(failed, x, y, w, h, max_y + 1)
    return x, y


def solve(inst):
    n, m, x0, y0, w, h, mov, eu, ev = inst
    t0 = time.perf_counter(); deadline = t0 + TIME_BUDGET
    deg, start, adj = graph_data(n, eu, ev)
    fixed = [i for i in range(n) if not mov[i]]
    movable = [i for i in range(n) if mov[i]]

    if not fixed:
        x = x0.copy(); y = y0.copy()
        order = bfs_order(n, mov, deg, start, adj)
        compact_pack(order, x, y, w, h, 0)
        return x, y

    smooth_x, smooth_y = compute_targets(
        n, x0, y0, mov, eu, ev, deg, deadline
    )

    # On smaller cases we can cheaply try both philosophies:
    # (1) preserve the supplied global placement and only legalize it;
    # (2) pull cells toward graph-barycentric targets.  We retain the lower
    # exact Manhattan cost.  This avoids catastrophic collapse on weakly
    # anchored graphs while still exploiting strong fixed-cell structure.
    if n < 2000:
        split = min(deadline - 0.05, t0 + 0.88)
        xa, ya = place_once(x0, y0, w, h, mov, deg, fixed, movable,
                            x0, y0, split)
        if time.perf_counter() < deadline - 0.10:
            xb, yb = place_once(x0, y0, w, h, mov, deg, fixed, movable,
                                smooth_x, smooth_y, deadline)
            if wire_cost(xb, yb, eu, ev) < wire_cost(xa, ya, eu, ev):
                return xb, yb
        return xa, ya

    return place_once(x0, y0, w, h, mov, deg, fixed, movable,
                      smooth_x, smooth_y, deadline)

def main():
    if len(sys.argv) == 3:
        with open(sys.argv[1], 'rb') as f: data = f.read()
        inst = read_instance(data)
        if inst is None: return
        x, y = solve(inst)
        with open(sys.argv[2], 'w') as f:
            f.write(''.join(f'{a} {b}\n' for a, b in zip(x, y)))
    else:
        inst = read_instance(sys.stdin.buffer.read())
        if inst is None: return
        x, y = solve(inst)
        sys.stdout.write(''.join(f'{a} {b}\n' for a, b in zip(x, y)))

if __name__ == '__main__':
    main()
