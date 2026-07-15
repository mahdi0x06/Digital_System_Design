#!/usr/bin/env python3
"""NEDA Q5 online LUT placer, Python standard library only.

Designed for a strict ~2 second wall-clock limit per case.
Default internal optimization budget is 1.65 seconds.
"""
from __future__ import annotations

import argparse
import math
import random
import sys
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

Point = tuple[int, int]
Signal = tuple[str, int]


@dataclass(slots=True)
class Instance:
    ni: int
    nc: int
    no: int
    input_pos: list[Point]
    adj: list[list[tuple[int, int]]]
    fixed: list[list[tuple[int, int, int]]]
    degree: list[int]


def parse_signal(token: str) -> Signal:
    if len(token) < 2 or token[0] not in "ic" or not token[1:].isdigit():
        raise ValueError(f"invalid signal: {token!r}")
    return token[0], int(token[1:])


def parse_instance(text: str) -> Instance:
    lines = [s.strip() for s in text.splitlines() if s.strip() and not s.lstrip().startswith("#")]
    if not lines:
        raise ValueError("empty input")
    ni, nc, no = map(int, lines[0].split())
    need = 1 + ni + nc + no
    if len(lines) < need:
        raise ValueError(f"expected {need} lines, got {len(lines)}")

    p = 1
    inputs: list[Point] = []
    for _ in range(ni):
        x, y = map(int, lines[p].split())
        inputs.append((x, y))
        p += 1

    fanins: list[list[Signal]] = []
    for _ in range(nc):
        t = lines[p].split()
        p += 1
        if len(t) != 4:
            raise ValueError("each LUT must have four inputs")
        fanins.append([parse_signal(z) for z in t])

    outputs: list[tuple[int, int, Signal]] = []
    for _ in range(no):
        t = lines[p].split()
        p += 1
        if len(t) != 3:
            raise ValueError("each output must be x y signal")
        outputs.append((int(t[0]), int(t[1]), parse_signal(t[2])))

    ac = [Counter() for _ in range(nc)]
    fc = [Counter() for _ in range(nc)]

    for dst, fs in enumerate(fanins):
        for kind, idx in fs:
            if kind == "i":
                if idx == 0:
                    continue
                if not 1 <= idx <= ni:
                    raise ValueError(f"input i{idx} outside range")
                fc[dst][inputs[idx - 1]] += 1
            else:
                if not 1 <= idx <= nc:
                    raise ValueError(f"cell c{idx} outside range")
                src = idx - 1
                if src != dst:
                    ac[src][dst] += 1
                    ac[dst][src] += 1

    for x, y, (kind, idx) in outputs:
        if kind == "c":
            if not 1 <= idx <= nc:
                raise ValueError(f"cell c{idx} outside range")
            fc[idx - 1][(x, y)] += 1
        elif idx != 0 and not 1 <= idx <= ni:
            raise ValueError(f"input i{idx} outside range")

    adj = [list(c.items()) for c in ac]
    fixed = [[(x, y, w) for (x, y), w in c.items()] for c in fc]
    degree = [sum(w for _, w in adj[u]) + sum(w for _, _, w in fixed[u]) for u in range(nc)]
    return Instance(ni, nc, no, inputs, adj, fixed, degree)


def weighted_median(items: list[tuple[int, int]], fallback: int) -> int:
    if not items:
        return fallback
    items.sort(key=lambda z: z[0])
    total = sum(w for _, w in items)
    acc = 0
    for value, weight in items:
        acc += weight
        if acc * 2 >= total:
            return value
    return items[-1][0]


def total_cost(inst: Instance, pos: list[Point]) -> int:
    s = 0
    for u, (xu, yu) in enumerate(pos):
        for v, w in inst.adj[u]:
            if v > u:
                xv, yv = pos[v]
                s += w * (abs(xu - xv) + abs(yu - yv))
        for x, y, w in inst.fixed[u]:
            s += w * (abs(xu - x) + abs(yu - y))
    return s


def fixed_center(inst: Instance) -> Point:
    pts = list(inst.input_pos)
    for fl in inst.fixed:
        pts.extend((x, y) for x, y, _ in fl)
    if not pts:
        return 0, 0
    xs = sorted(x for x, _ in pts)
    ys = sorted(y for _, y in pts)
    return xs[len(xs) // 2], ys[len(ys) // 2]


def target_positions(inst: Instance, rng: random.Random, variant: int, deadline: float) -> list[Point]:
    n = inst.nc
    cx, cy = fixed_center(inst)
    side = max(2, int(math.sqrt(max(1, n))))
    pos: list[Point] = []
    for u in range(n):
        if variant == 0:
            dx = (u % (2 * side + 1)) - side
            dy = ((u // (2 * side + 1)) % (2 * side + 1)) - side
        else:
            dx = rng.randint(-side, side)
            dy = rng.randint(-side, side)
        pos.append((max(0, cx + dx), max(0, cy + dy)))

    order = sorted(range(n), key=inst.degree.__getitem__, reverse=True)
    sweeps = 7 if n > 250 else 10
    for _ in range(sweeps):
        changed = 0
        for u in order:
            if time.perf_counter() >= deadline:
                return pos
            xs: list[tuple[int, int]] = []
            ys: list[tuple[int, int]] = []
            for v, w in inst.adj[u]:
                x, y = pos[v]
                xs.append((x, w)); ys.append((y, w))
            for x, y, w in inst.fixed[u]:
                xs.append((x, w)); ys.append((y, w))
            ox, oy = pos[u]
            nx = max(0, weighted_median(xs, ox))
            ny = max(0, weighted_median(ys, oy))
            if variant and rng.random() < 0.08:
                nx = max(0, nx + rng.choice((-1, 0, 1)))
                ny = max(0, ny + rng.choice((-1, 0, 1)))
            if nx != ox or ny != oy:
                pos[u] = (nx, ny)
                changed += 1
        if changed == 0:
            break
    return pos


def shell_points(cx: int, cy: int, radius: int):
    if radius == 0:
        yield cx, cy
        return
    r = radius
    for dx in range(-r, r + 1):
        dy = r - abs(dx)
        yield cx + dx, cy + dy
        if dy:
            yield cx + dx, cy - dy


def legalize(inst: Instance, target: list[Point], rng: random.Random, deadline: float) -> list[Point]:
    n = inst.nc
    pos: list[Point | None] = [None] * n
    used: set[Point] = set()
    order = sorted(range(n), key=inst.degree.__getitem__, reverse=True)
    max_r = max(6, int(math.sqrt(max(1, n))) + 3)

    for u in order:
        tx, ty = target[u]
        best: Point | None = None
        best_score = 10**30
        # Examine close shells only; this is much cheaper than building a full candidate list.
        for r in range(max_r + 1):
            for x, y in shell_points(tx, ty, r):
                q = (x, y)
                if x < 0 or y < 0 or q in used:
                    continue
                score = 2 * r
                for fx, fy, w in inst.fixed[u]:
                    score += w * (abs(x - fx) + abs(y - fy))
                for v, w in inst.adj[u]:
                    pv = pos[v]
                    if pv is not None:
                        score += w * (abs(x - pv[0]) + abs(y - pv[1]))
                if score < best_score:
                    best_score = score
                    best = q
            # Once a good close point exists, farther shells cannot usually compensate.
            if best is not None and r >= 3:
                break
            if time.perf_counter() >= deadline:
                break
        if best is None:
            r = 0
            while best is None:
                for x, y in shell_points(tx, ty, r):
                    q = (x, y)
                    if x >= 0 and y >= 0 and q not in used:
                        best = q
                        break
                r += 1
        pos[u] = best
        used.add(best)
    return [q for q in pos if q is not None]


class State:
    __slots__ = ("inst", "pos", "at", "cost")

    def __init__(self, inst: Instance, pos: list[Point]):
        self.inst = inst
        self.pos = pos
        self.at = {q: u for u, q in enumerate(pos)}
        self.cost = total_cost(inst, pos)

    def node_cost_at(self, u: int, x: int, y: int) -> int:
        s = 0
        pos = self.pos
        for v, w in self.inst.adj[u]:
            xv, yv = pos[v]
            s += w * (abs(x - xv) + abs(y - yv))
        for fx, fy, w in self.inst.fixed[u]:
            s += w * (abs(x - fx) + abs(y - fy))
        return s

    def delta_move(self, u: int, q: Point) -> int:
        ox, oy = self.pos[u]
        return self.node_cost_at(u, q[0], q[1]) - self.node_cost_at(u, ox, oy)

    def apply_move(self, u: int, q: Point, d: int) -> None:
        old = self.pos[u]
        del self.at[old]
        self.pos[u] = q
        self.at[q] = u
        self.cost += d

    def delta_swap(self, u: int, v: int) -> int:
        if u == v:
            return 0
        pos = self.pos
        xu, yu = pos[u]
        xv, yv = pos[v]
        d = 0
        # Only incident edges can change. Edge u-v itself remains unchanged.
        for k, w in self.inst.adj[u]:
            if k != v:
                xk, yk = pos[k]
                d += w * ((abs(xv - xk) + abs(yv - yk)) - (abs(xu - xk) + abs(yu - yk)))
        for fx, fy, w in self.inst.fixed[u]:
            d += w * ((abs(xv - fx) + abs(yv - fy)) - (abs(xu - fx) + abs(yu - fy)))
        for k, w in self.inst.adj[v]:
            if k != u:
                xk, yk = pos[k]
                d += w * ((abs(xu - xk) + abs(yu - yk)) - (abs(xv - xk) + abs(yv - yk)))
        for fx, fy, w in self.inst.fixed[v]:
            d += w * ((abs(xu - fx) + abs(yu - fy)) - (abs(xv - fx) + abs(yv - fy)))
        return d

    def apply_swap(self, u: int, v: int, d: int) -> None:
        pu, pv = self.pos[u], self.pos[v]
        self.pos[u], self.pos[v] = pv, pu
        self.at[pu], self.at[pv] = v, u
        self.cost += d


def median_point(inst: Instance, state: State, u: int) -> Point:
    xs: list[tuple[int, int]] = []
    ys: list[tuple[int, int]] = []
    for v, w in inst.adj[u]:
        x, y = state.pos[v]
        xs.append((x, w)); ys.append((y, w))
    for x, y, w in inst.fixed[u]:
        xs.append((x, w)); ys.append((y, w))
    ox, oy = state.pos[u]
    return max(0, weighted_median(xs, ox)), max(0, weighted_median(ys, oy))


def local_descent(inst: Instance, st: State, rng: random.Random, deadline: float, passes: int) -> None:
    order = sorted(range(inst.nc), key=inst.degree.__getitem__, reverse=True)
    for _ in range(passes):
        improved = False
        # Rotate order instead of allocating and sorting every pass.
        if order:
            shift = rng.randrange(len(order))
            current = order[shift:] + order[:shift]
        else:
            current = order
        for u in current:
            if time.perf_counter() >= deadline:
                return
            mx, my = median_point(inst, st, u)
            best_d = 0
            best_q: Point | None = None
            best_v = -1
            # Deterministic shells 0..3: at most 25 candidates.
            for r in range(4):
                for x, y in shell_points(mx, my, r):
                    if x < 0 or y < 0:
                        continue
                    q = (x, y)
                    v = st.at.get(q)
                    if v is None:
                        d = st.delta_move(u, q)
                        if d < best_d:
                            best_d, best_q, best_v = d, q, -1
                    elif v != u:
                        d = st.delta_swap(u, v)
                        if d < best_d:
                            best_d, best_q, best_v = d, None, v
            if best_q is not None:
                st.apply_move(u, best_q, best_d)
                improved = True
            elif best_v >= 0:
                st.apply_swap(u, best_v, best_d)
                improved = True
        if not improved:
            break


def anneal(inst: Instance, st: State, rng: random.Random, deadline: float) -> None:
    n = inst.nc
    if n < 2:
        return
    # A cheap temperature estimate.
    samples: list[int] = []
    for _ in range(min(48, n * 2)):
        u = rng.randrange(n); v = rng.randrange(n)
        if u != v:
            d = st.delta_swap(u, v)
            if d > 0:
                samples.append(d)
    samples.sort()
    temp = float(samples[len(samples) // 2]) if samples else 2.0
    temp = max(0.75, temp)

    best_cost = st.cost
    best_pos = st.pos[:]
    max_moves = 22000 if n <= 120 else (30000 if n <= 400 else 38000)
    moves = 0
    check_mask = 63

    while moves < max_moves and temp > 0.08:
        if time.perf_counter() >= deadline:
            break
        accepted = 0
        batch = min(384, max(96, n * 3))
        for _ in range(batch):
            moves += 1
            if (moves & check_mask) == 0 and time.perf_counter() >= deadline:
                break
            u = rng.randrange(n)
            if rng.random() < 0.72:
                mx, my = median_point(inst, st, u)
                r = 2 if temp < 2.0 else 4
                # Pick directly from a Manhattan diamond without building a list.
                dx = rng.randint(-r, r)
                rem = r - abs(dx)
                dy = rng.randint(-rem, rem) if rem else 0
                q = (max(0, mx + dx), max(0, my + dy))
                v = st.at.get(q)
                if v is None:
                    d = st.delta_move(u, q); kind = 0; arg = q
                elif v != u:
                    d = st.delta_swap(u, v); kind = 1; arg = v
                else:
                    continue
            else:
                v = rng.randrange(n)
                if v == u:
                    continue
                d = st.delta_swap(u, v); kind = 1; arg = v

            if d <= 0 or rng.random() < math.exp(-d / temp):
                if kind == 0:
                    st.apply_move(u, arg, d)  # type: ignore[arg-type]
                else:
                    st.apply_swap(u, arg, d)  # type: ignore[arg-type]
                accepted += 1
                if st.cost < best_cost:
                    best_cost = st.cost
                    best_pos = st.pos[:]
        ratio = accepted / batch
        temp *= 0.92 if ratio > 0.12 else 0.80

    if best_cost < st.cost:
        st.pos = best_pos
        st.at = {q: u for u, q in enumerate(best_pos)}
        st.cost = best_cost


def solve(inst: Instance, seconds: float, restarts: int, seed: int) -> tuple[list[Point], int]:
    if inst.nc == 0:
        return [], 0

    # Reserve roughly 0.15 s for parsing, validation and output under a 2 s judge limit.
    budget = min(max(0.05, seconds), 1.72)
    deadline = time.perf_counter() + budget

    # Large cases benefit more from one strong start than many incomplete starts.
    if inst.nc > 500:
        restarts = 1
    elif inst.nc > 180:
        restarts = min(restarts, 2)
    else:
        restarts = min(restarts, 3)

    best_pos: list[Point] | None = None
    best_cost = 10**30

    for r in range(max(1, restarts)):
        if time.perf_counter() >= deadline:
            break
        rng = random.Random(seed + 1000003 * r)
        left = deadline - time.perf_counter()
        local_deadline = min(deadline, time.perf_counter() + left / max(1, restarts - r))
        targets = target_positions(inst, rng, r, local_deadline)
        pos = legalize(inst, targets, rng, local_deadline)
        st = State(inst, pos)
        local_descent(inst, st, rng, local_deadline, 2)
        anneal(inst, st, rng, local_deadline)
        local_descent(inst, st, rng, local_deadline, 3)
        exact = total_cost(inst, st.pos)
        if exact < best_cost:
            best_cost = exact
            best_pos = st.pos[:]

    if best_pos is None:
        rng = random.Random(seed)
        targets = target_positions(inst, rng, 0, deadline)
        best_pos = legalize(inst, targets, rng, deadline)
        best_cost = total_cost(inst, best_pos)

    if len(best_pos) != inst.nc or len(set(best_pos)) != inst.nc:
        raise RuntimeError("invalid placement")
    if any(x < 0 or y < 0 for x, y in best_pos):
        raise RuntimeError("negative coordinate")
    return best_pos, int(best_cost)


def main() -> None:
    ap = argparse.ArgumentParser(description="NEDA Q5 online optimizer, stdlib only, under 2 seconds")
    ap.add_argument("input", nargs="?", help="input file; omit for stdin")
    ap.add_argument("output", nargs="?", help="output file; omit for stdout")
    ap.add_argument("--time", type=float, default=1.65, help="internal time budget, capped at 1.72 s")
    ap.add_argument("--restarts", type=int, default=3)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()

    text = Path(args.input).read_text(encoding="utf-8-sig") if args.input else sys.stdin.read()
    inst = parse_instance(text)
    pos, cost = solve(inst, args.time, args.restarts, args.seed)
    out = "".join(f"{x} {y}\n" for x, y in pos)
    if args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(out, encoding="utf-8")
    else:
        sys.stdout.write(out)
    print(f"# Total cost: {cost}", file=sys.stderr)


if __name__ == "__main__":
    main()
