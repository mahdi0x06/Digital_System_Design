#!/usr/bin/env python3
"""
Offline optimizer for NEDA Problem 4: map an ASCII AIGER (.aag) network
into 4-input, single-output logic blocks while minimizing block count.

The mapper uses:
  * 4-feasible priority-cut enumeration
  * optional exact MILP mapping (SciPy/HiGHS) on manageable instances
  * area-flow initialization + exact local area recovery fallback
  * phase-aware LUT generation, so complemented AIG edges are free internally
  * randomized equivalence checking before emitting the result

Usage:
    python optimizer_q4_offline.py < input.aag > output.txt
    python optimizer_q4_offline.py input.aag -o output.txt

SciPy is optional. Without it, the heuristic mapper is used.
"""
from __future__ import annotations

import argparse
import math
import random
import sys
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

K = 4
DEFAULT_CUT_LIMIT = 96
EXACT_MAX_GATES = 3500
EXACT_MAX_VARS = 120_000


@dataclass
class AIG:
    M: int
    I: int
    L: int
    O: int
    A: int
    inputs: List[int]
    outputs: List[int]
    ands: Dict[int, Tuple[int, int]]  # node variable -> two input literals
    topo: List[int]
    fanout: Dict[int, int]


def _data_lines(text: str) -> List[str]:
    out = []
    for raw in text.splitlines():
        s = raw.strip()
        if not s or s.startswith("c"):
            # In AIGER, a line exactly beginning the comment section is "c".
            if s == "c":
                break
            continue
        out.append(s)
    return out


def parse_aag(text: str) -> AIG:
    lines = _data_lines(text)
    if not lines:
        raise ValueError("empty input")
    h = lines[0].split()
    if len(h) < 6 or h[0] != "aag":
        raise ValueError("input must be an ASCII AIGER file beginning with 'aag'")
    M, I, L, O, A = map(int, h[1:6])
    if L != 0:
        raise ValueError("this mapper currently supports combinational AAGs only (L must be 0)")
    need = 1 + I + L + O + A
    if len(lines) < need:
        raise ValueError(f"truncated AAG: expected at least {need} data lines")

    p = 1
    inputs = [int(lines[p + j].split()[0]) for j in range(I)]
    p += I + L
    outputs = [int(lines[p + j].split()[0]) for j in range(O)]
    p += O

    ands: Dict[int, Tuple[int, int]] = {}
    topo: List[int] = []
    for j in range(A):
        lhs, r0, r1 = map(int, lines[p + j].split()[:3])
        if lhs & 1:
            raise ValueError("AND lhs literal must be even")
        n = lhs >> 1
        ands[n] = (r0, r1)
        topo.append(n)

    # AAG normally lists ANDs in topological order, but sort is a safe fallback.
    topo.sort()
    fanout = {n: 0 for n in ands}
    for n in topo:
        for lit in ands[n]:
            v = lit >> 1
            if v in fanout:
                fanout[v] += 1
    for lit in outputs:
        v = lit >> 1
        if v in fanout:
            fanout[v] += 1

    return AIG(M, I, L, O, A, inputs, outputs, ands, topo, fanout)


def merge_sorted_unique(a: Tuple[int, ...], b: Tuple[int, ...]) -> Optional[Tuple[int, ...]]:
    i = j = 0
    out: List[int] = []
    while i < len(a) or j < len(b):
        if j == len(b) or (i < len(a) and a[i] < b[j]):
            x = a[i]; i += 1
        elif i == len(a) or b[j] < a[i]:
            x = b[j]; j += 1
        else:
            x = a[i]; i += 1; j += 1
        if not out or out[-1] != x:
            out.append(x)
            if len(out) > K:
                return None
    return tuple(out)


def remove_dominated(cuts: Iterable[Tuple[int, ...]]) -> List[Tuple[int, ...]]:
    uniq = sorted(set(cuts), key=lambda c: (len(c), c))
    kept: List[Tuple[int, ...]] = []
    sets: List[Set[int]] = []
    for c in uniq:
        sc = set(c)
        if any(s.issubset(sc) for s in sets):
            continue
        kept.append(c)
        sets.append(sc)
    return kept


def enumerate_priority_cuts(aig: AIG, cut_limit: int) -> Tuple[Dict[int, List[Tuple[int, ...]]], Dict[int, float], Dict[int, int]]:
    pi_vars = {lit >> 1 for lit in aig.inputs}
    cuts: Dict[int, List[Tuple[int, ...]]] = {v: [(v,)] for v in pi_vars}
    flow: Dict[int, float] = {v: 0.0 for v in pi_vars}
    level: Dict[int, int] = {v: 0 for v in pi_vars}

    for n in aig.topo:
        l0, l1 = aig.ands[n]
        u, v = l0 >> 1, l1 >> 1
        cu = cuts.get(u, [(u,)]) if u else [tuple()]
        cv = cuts.get(v, [(v,)]) if v else [tuple()]

        merged: List[Tuple[int, ...]] = []
        for x in cu:
            for y in cv:
                z = merge_sorted_unique(x, y)
                if z is not None and z != (n,):
                    merged.append(z)

        merged = remove_dominated(merged)
        if not merged:
            # This should only happen for malformed/non-topological input.
            merged = [tuple(sorted({q for q in (u, v) if q}))]

        def score(c: Tuple[int, ...]) -> Tuple[float, int, int, Tuple[int, ...]]:
            af = 1.0
            dep_level = 0
            for leaf in c:
                if leaf in aig.ands:
                    af += flow.get(leaf, 1.0) / max(1, aig.fanout.get(leaf, 1))
                    dep_level = max(dep_level, level.get(leaf, 0))
            # Favor low estimated area, then smaller support and lower depth.
            return (af, len(c), dep_level, c)

        merged.sort(key=score)
        candidates = merged[:cut_limit]
        best = candidates[0]
        flow[n] = score(best)[0]
        level[n] = 1 + max((level.get(x, 0) for x in best if x in aig.ands), default=0)
        cuts[n] = candidates + [(n,)]  # trivial cut is needed by parents only

    return cuts, flow, level


def lut_candidates(cuts: Dict[int, List[Tuple[int, ...]]], n: int) -> List[Tuple[int, ...]]:
    return [c for c in cuts[n] if c != (n,)]


def solve_exact_milp(aig: AIG, cuts: Dict[int, List[Tuple[int, ...]]]) -> Optional[Dict[int, Tuple[int, ...]]]:
    """Exact minimum cover over the enumerated cut family."""
    if aig.A > EXACT_MAX_GATES:
        return None
    try:
        import numpy as np
        from scipy.optimize import Bounds, LinearConstraint, milp
        from scipy.sparse import coo_matrix
    except Exception:
        return None

    roots = sorted({lit >> 1 for lit in aig.outputs if (lit >> 1) in aig.ands})
    nodes = aig.topo
    vars_: List[Tuple[int, int]] = []
    by_node: Dict[int, List[int]] = {}
    for n in nodes:
        cs = lut_candidates(cuts, n)
        ids = []
        for j in range(len(cs)):
            ids.append(len(vars_)); vars_.append((n, j))
        by_node[n] = ids
    nv = len(vars_)
    if nv == 0 or nv > EXACT_MAX_VARS:
        return None

    rows: List[int] = []
    cols: List[int] = []
    vals: List[float] = []
    lb: List[float] = []
    ub: List[float] = []
    r = 0

    # At most one implementation cut per AIG node.
    for n in nodes:
        for idx in by_node[n]:
            rows.append(r); cols.append(idx); vals.append(1.0)
        lb.append(0.0); ub.append(1.0); r += 1

    # Every internal output root must be implemented.
    for n in roots:
        for idx in by_node[n]:
            rows.append(r); cols.append(idx); vals.append(1.0)
        lb.append(1.0); ub.append(1.0); r += 1

    # If a cut is selected, each internal cut leaf must itself be implemented.
    for pidx, (n, j) in enumerate(vars_):
        for leaf in lut_candidates(cuts, n)[j]:
            if leaf not in aig.ands:
                continue
            rows.append(r); cols.append(pidx); vals.append(1.0)
            for qidx in by_node[leaf]:
                rows.append(r); cols.append(qidx); vals.append(-1.0)
            lb.append(-math.inf); ub.append(0.0); r += 1

    A = coo_matrix((vals, (rows, cols)), shape=(r, nv)).tocsr()
    c = np.ones(nv, dtype=float)
    integrality = np.ones(nv, dtype=np.int8)
    try:
        res = milp(
            c=c,
            integrality=integrality,
            bounds=Bounds(np.zeros(nv), np.ones(nv)),
            constraints=LinearConstraint(A, np.asarray(lb), np.asarray(ub)),
            options={"time_limit": 90.0, "mip_rel_gap": 0.0, "presolve": True},
        )
    except Exception:
        return None
    if res.x is None:
        return None

    chosen: Dict[int, Tuple[int, ...]] = {}
    for idx, value in enumerate(res.x):
        if value > 0.5:
            n, j = vars_[idx]
            chosen[n] = lut_candidates(cuts, n)[j]
    return chosen if all(n in chosen for n in roots) else None


def initial_heuristic_mapping(aig: AIG, cuts: Dict[int, List[Tuple[int, ...]]], flow: Dict[int, float]) -> Dict[int, Tuple[int, ...]]:
    chosen: Dict[int, Tuple[int, ...]] = {}
    for n in aig.topo:
        cs = lut_candidates(cuts, n)
        def key(c: Tuple[int, ...]) -> Tuple[float, int, Tuple[int, ...]]:
            val = 1.0 + sum(flow.get(x, 0.0) / max(1, aig.fanout.get(x, 1)) for x in c if x in aig.ands)
            return (val, len(c), c)
        chosen[n] = min(cs, key=key)
    return chosen


def active_cover(aig: AIG, chosen: Dict[int, Tuple[int, ...]]) -> Set[int]:
    active: Set[int] = set()
    stack = [lit >> 1 for lit in aig.outputs if (lit >> 1) in aig.ands]
    while stack:
        n = stack.pop()
        if n in active:
            continue
        active.add(n)
        for leaf in chosen[n]:
            if leaf in aig.ands:
                stack.append(leaf)
    return active


def exact_area_recovery(aig: AIG, cuts: Dict[int, List[Tuple[int, ...]]], chosen: Dict[int, Tuple[int, ...]], rounds: int = 4) -> Dict[int, Tuple[int, ...]]:
    """Coordinate descent using the exact size of the currently induced cover."""
    best_active = active_cover(aig, chosen)
    best_size = len(best_active)

    for _ in range(rounds):
        improved = False
        # Roots-to-leaves tends to expose sharing opportunities early.
        active = active_cover(aig, chosen)
        for n in reversed(aig.topo):
            if n not in active:
                continue
            old = chosen[n]
            local_best = old
            local_size = len(active)
            for c in lut_candidates(cuts, n):
                if c == old:
                    continue
                chosen[n] = c
                trial = active_cover(aig, chosen)
                sz = len(trial)
                if sz < local_size or (sz == local_size and (len(c), c) < (len(local_best), local_best)):
                    local_size = sz
                    local_best = c
            chosen[n] = local_best
            if local_best != old:
                improved = True
                active = active_cover(aig, chosen)
        now = active_cover(aig, chosen)
        if len(now) < best_size:
            best_size = len(now)
            best_active = set(now)
        if not improved:
            break
    return chosen


def choose_phases(aig: AIG, active: Set[int]) -> Dict[int, int]:
    phase = {n: 0 for n in active}
    wants: Dict[int, List[int]] = {}
    for lit in aig.outputs:
        n = lit >> 1
        if n in active:
            wants.setdefault(n, []).append(lit & 1)
    for n, xs in wants.items():
        phase[n] = 1 if sum(xs) > len(xs) / 2 else 0
    return phase


def eval_node_on_cut(aig: AIG, root: int, leaves: Tuple[int, ...], phase: Dict[int, int]) -> int:
    """Return a 16-bit truth table in the problem's row ordering."""
    leaf_pos = {v: i for i, v in enumerate(leaves)}
    table = 0
    for row in range(16):
        # Problem rows are in0,in1,in2,in3 with in3 changing fastest.
        input_bits = [((row >> (3 - i)) & 1) for i in range(4)]
        memo: Dict[int, int] = {0: 0}

        def node_value(v: int) -> int:
            if v == 0:
                return 0
            if v in leaf_pos:
                bit = input_bits[leaf_pos[v]]
                # Actual LUT input is the emitted phase of this leaf block.
                return bit ^ phase.get(v, 0)
            if v in memo:
                return memo[v]
            a, b = aig.ands[v]
            va = node_value(a >> 1) ^ (a & 1)
            vb = node_value(b >> 1) ^ (b & 1)
            memo[v] = va & vb
            return memo[v]

        out = node_value(root) ^ phase.get(root, 0)
        table |= (out & 1) << row
    return table


def table_hex(table: int) -> str:
    # Four nibbles are written from truth-table indices 0..3 upward.
    return "".join(format((table >> (4 * q)) & 0xF, "x") for q in range(4))


def emit_mapping(aig: AIG, chosen: Dict[int, Tuple[int, ...]]) -> Tuple[str, int]:
    active = active_cover(aig, chosen)
    phase = choose_phases(aig, active)
    pi_index = {lit >> 1: i + 1 for i, lit in enumerate(aig.inputs)}

    order: List[int] = []
    seen: Set[int] = set()
    def visit(n: int) -> None:
        if n in seen:
            return
        seen.add(n)
        for leaf in chosen[n]:
            if leaf in active:
                visit(leaf)
        order.append(n)
    for lit in aig.outputs:
        n = lit >> 1
        if n in active:
            visit(n)

    block_id: Dict[int, int] = {}
    block_lines: List[str] = []
    for n in order:
        leaves = chosen[n]
        refs: List[str] = []
        for leaf in leaves:
            if leaf in block_id:
                refs.append(f"c{block_id[leaf]}")
            elif leaf in pi_index:
                refs.append(f"i{pi_index[leaf]}")
            elif leaf == 0:
                refs.append("i0")
            else:
                raise RuntimeError(f"unmapped internal cut leaf {leaf}")
        refs += ["i0"] * (4 - len(refs))
        tt = eval_node_on_cut(aig, n, leaves, phase)
        block_lines.append(" ".join(refs + [table_hex(tt)]))
        block_id[n] = len(block_lines)

    # Helpers are shared by source signal and desired inversion.
    helper: Dict[Tuple[str, int], int] = {}
    output_refs: List[str] = []
    for lit in aig.outputs:
        n, inv = lit >> 1, lit & 1
        if n == 0:
            if inv == 0:
                output_refs.append("i0")
            else:
                key = ("i0", 1)
                if key not in helper:
                    block_lines.append("i0 i0 i0 i0 ffff")
                    helper[key] = len(block_lines)
                output_refs.append(f"c{helper[key]}")
        elif n in pi_index:
            src = f"i{pi_index[n]}"
            if inv == 0:
                output_refs.append(src)
            else:
                key = (src, 1)
                if key not in helper:
                    # NOT(first input): rows 0..7 are 1 and 8..15 are 0.
                    block_lines.append(f"{src} i0 i0 i0 ff00")
                    helper[key] = len(block_lines)
                output_refs.append(f"c{helper[key]}")
        else:
            src = f"c{block_id[n]}"
            mismatch = inv ^ phase.get(n, 0)
            if mismatch == 0:
                output_refs.append(src)
            else:
                key = (src, 1)
                if key not in helper:
                    block_lines.append(f"{src} i0 i0 i0 ff00")
                    helper[key] = len(block_lines)
                output_refs.append(f"c{helper[key]}")

    text = "\n".join([str(len(block_lines)), *block_lines, *output_refs]) + "\n"
    return text, len(block_lines)


def parse_emitted(text: str) -> Tuple[List[Tuple[List[str], int]], List[str]]:
    ls = [x.strip() for x in text.splitlines() if x.strip()]
    k = int(ls[0])
    blocks = []
    for s in ls[1:1+k]:
        p = s.split()
        blocks.append((p[:4], int("".join(reversed(p[4])), 16)))
    return blocks, ls[1+k:]


def verify(aig: AIG, emitted: str, trials: int = 256) -> None:
    blocks, outrefs = parse_emitted(emitted)
    if len(outrefs) != aig.O:
        raise RuntimeError("wrong number of output lines")
    rng = random.Random(0xA164)
    vectors: List[int]
    if aig.I <= 12:
        vectors = list(range(1 << aig.I))
    else:
        vectors = [0, (1 << aig.I) - 1] + [rng.getrandbits(aig.I) for _ in range(trials)]
    pi_vars = [lit >> 1 for lit in aig.inputs]

    for vec in vectors:
        values: Dict[int, int] = {0: 0}
        for j, v in enumerate(pi_vars):
            values[v] = (vec >> j) & 1
        for n in aig.topo:
            a, b = aig.ands[n]
            values[n] = (values[a >> 1] ^ (a & 1)) & (values[b >> 1] ^ (b & 1))
        expected = [values[lit >> 1] ^ (lit & 1) for lit in aig.outputs]

        cvals = [0]
        def refval(ref: str) -> int:
            idx = int(ref[1:])
            return 0 if ref[0] == 'i' and idx == 0 else ((vec >> (idx - 1)) & 1 if ref[0] == 'i' else cvals[idx])
        for refs, tt in blocks:
            bits = [refval(r) for r in refs]
            row = (bits[0] << 3) | (bits[1] << 2) | (bits[2] << 1) | bits[3]
            cvals.append((tt >> row) & 1)
        got = [refval(r) for r in outrefs]
        if got != expected:
            raise RuntimeError(f"equivalence check failed for vector {vec}: got {got}, expected {expected}")


def optimize(text: str, cut_limit: int = DEFAULT_CUT_LIMIT, use_milp: bool = True) -> Tuple[str, str]:
    aig = parse_aag(text)
    cuts, flow, _ = enumerate_priority_cuts(aig, cut_limit)
    method = "heuristic"
    chosen = solve_exact_milp(aig, cuts) if use_milp else None
    if chosen is not None:
        # Fill inactive nodes for shared downstream code.
        fallback = initial_heuristic_mapping(aig, cuts, flow)
        fallback.update(chosen)
        chosen = fallback
        method = "exact-MILP-over-priority-cuts"
    else:
        chosen = initial_heuristic_mapping(aig, cuts, flow)
        chosen = exact_area_recovery(aig, cuts, chosen)
    emitted, count = emit_mapping(aig, chosen)
    verify(aig, emitted)
    return emitted, f"method={method}, ANDs={aig.A}, LUTs={count}, cut_limit={cut_limit}"


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("input", help="input .aag file")
    ap.add_argument("output", help="output .txt file")
    ap.add_argument("--cut-limit", type=int, default=DEFAULT_CUT_LIMIT)
    ap.add_argument(
        "--no-milp",
        action="store_true",
        help="disable SciPy/HiGHS exact mapping"
    )
    ap.add_argument(
        "--stats",
        action="store_true",
        help="print mapping statistics to stderr"
    )
    args = ap.parse_args(argv)

    with open(args.input, "r", encoding="utf-8") as f:
        text = f.read()

    result, stats = optimize(
        text,
        max(8, args.cut_limit),
        not args.no_milp
    )

    with open(args.output, "w", encoding="utf-8", newline="\n") as f:
        f.write(result)

    if args.stats:
        print(stats, file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
