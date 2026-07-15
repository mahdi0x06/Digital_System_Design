#!/usr/bin/env python3
"""Standalone portfolio AIG optimizer: two embedded strategies, one output."""
from __future__ import annotations

# ===== Embedded strategy A =====
from dataclasses import dataclass
import os
import shutil
import sys
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple
A_Literal = int
A_Var = int
A_AndTable = Dict[A_Var, Tuple[A_Literal, A_Literal]]

@dataclass
class A_Aag:
    inputs: List[A_Literal]
    outputs: List[A_Literal]
    ands: List[Tuple[A_Literal, A_Literal, A_Literal]]

class A_AigBuilder:

    def __init__(self, input_count: int) -> None:
        self.input_count = input_count
        self.next_var = input_count + 1
        self.nodes: A_AndTable = {}
        self.hash: Dict[Tuple[A_Literal, A_Literal], A_Literal] = {}

    def child_pair(self, lit: A_Literal) -> Optional[Tuple[A_Literal, A_Literal]]:
        if lit & 1:
            return None
        var = lit >> 1
        if var <= self.input_count:
            return None
        return self.nodes.get(var)

    def _new_and(self, a: A_Literal, b: A_Literal) -> A_Literal:
        if a > b:
            a, b = (b, a)
        key = (a, b)
        old = self.hash.get(key)
        if old is not None:
            return old
        var = self.next_var
        self.next_var += 1
        lit = var << 1
        self.nodes[var] = key
        self.hash[key] = lit
        return lit

    def mk_and(self, a: A_Literal, b: A_Literal) -> A_Literal:
        a, b = (int(a), int(b))
        if a == 0 or b == 0:
            return 0
        if a == 1:
            return b
        if b == 1:
            return a
        if a == b:
            return a
        if a == b ^ 1:
            return 0
        for x, y in ((a, b), (b, a)):
            y_pair = self.child_pair(y)
            if y_pair is not None:
                p, q = y_pair
                if x == p or x == q:
                    return y
                if x == p ^ 1 or x == q ^ 1:
                    return 0
            if y & 1:
                inv_pair = self.child_pair(y ^ 1)
                if inv_pair is not None:
                    p, q = inv_pair
                    if x == p:
                        return self.mk_and(x, q ^ 1)
                    if x == q:
                        return self.mk_and(x, p ^ 1)
                    if x == p ^ 1 or x == q ^ 1:
                        return x
        a_pair = self.child_pair(a)
        b_pair = self.child_pair(b)
        if a_pair is not None and b_pair is not None:
            a_set = set(a_pair)
            b_set = set(b_pair)
            common = a_set & b_set
            if common:
                shared = min(common)
                a_other = a_pair[1] if a_pair[0] == shared else a_pair[0]
                b_other = b_pair[1] if b_pair[0] == shared else b_pair[0]
                return self.mk_and(shared, self.mk_and(a_other, b_other))
        if a > b:
            a, b = (b, a)
        return self._new_and(a, b)

def A_parse_aag(path: str) -> Optional[A_Aag]:
    with open(path, 'r', encoding='ascii', errors='strict') as f:
        raw_lines = [line.rstrip('\n') for line in f]
    if not raw_lines:
        return None
    header = raw_lines[0].split()
    if len(header) < 6 or header[0] != 'aag':
        return None
    try:
        _m, input_count, latch_count, output_count, and_count = map(int, header[1:6])
    except ValueError:
        return None
    if latch_count != 0:
        return None
    pos = 1
    try:
        inputs = [int(raw_lines[pos + i].strip()) for i in range(input_count)]
        pos += input_count + latch_count
        outputs = [int(raw_lines[pos + i].strip()) for i in range(output_count)]
        pos += output_count
        ands = []
        for i in range(and_count):
            lhs, rhs0, rhs1 = map(int, raw_lines[pos + i].split()[:3])
            ands.append((lhs, rhs0, rhs1))
    except (IndexError, ValueError):
        return None
    return A_Aag(inputs=inputs, outputs=outputs, ands=ands)

def A_invert_ast(ast):
    if ast[0] == 'not':
        return ast[1]
    if ast[0] == 'const':
        return ('const', ast[1] ^ 1)
    return ('not', ast)

def A_ast_cost(ast) -> int:
    kind = ast[0]
    if kind in ('const', 'var'):
        return 0
    if kind == 'not':
        return A_ast_cost(ast[1])
    return 1 + A_ast_cost(ast[1]) + A_ast_cost(ast[2])

def A_truth_var(index: int, nvars: int) -> int:
    truth = 0
    for assignment in range(1 << nvars):
        if assignment >> index & 1:
            truth |= 1 << assignment
    return truth

def A_truth_mask(nvars: int) -> int:
    return (1 << (1 << nvars)) - 1

def A_build_library(max_inputs: int=3, max_cost: int=4):
    libraries = []
    for nvars in range(max_inputs + 1):
        mask = A_truth_mask(nvars)
        best: Dict[int, Tuple[int, object]] = {0: (0, ('const', 0)), mask: (0, ('const', 1))}
        for i in range(nvars):
            t = A_truth_var(i, nvars)
            best.setdefault(t, (0, ('var', i)))
            best.setdefault(t ^ mask, (0, A_invert_ast(('var', i))))
        changed = True
        while changed:
            changed = False
            items = list(best.items())
            for ta, (ca, aa) in items:
                for tb, (cb, ab) in items:
                    cost = ca + cb + 1
                    if cost > max_cost:
                        continue
                    ast = ('and', aa, ab)
                    for truth, candidate in ((ta & tb, ast), (ta & tb ^ mask, A_invert_ast(ast))):
                        old = best.get(truth)
                        if old is None or cost < old[0]:
                            best[truth] = (cost, candidate)
                            changed = True
        libraries.append(best)
    return libraries
A_LIBRARIES = A_build_library()

@dataclass(frozen=True)
class A_Cut:
    leaves: Tuple[A_Literal, ...]
    truth: int

def A_align_truth(truth: int, old_leaves: Tuple[A_Literal, ...], new_leaves: Tuple[A_Literal, ...]) -> int:
    if old_leaves == new_leaves:
        return truth
    positions = [new_leaves.index(leaf) for leaf in old_leaves]
    result = 0
    for assignment in range(1 << len(new_leaves)):
        old_assignment = 0
        for old_index, new_index in enumerate(positions):
            if assignment >> new_index & 1:
                old_assignment |= 1 << old_index
        if truth >> old_assignment & 1:
            result |= 1 << assignment
    return result

def A_unique_cuts(cuts: Iterable[A_Cut], limit: int=14) -> List[A_Cut]:
    seen = set()
    result = []
    for cut in sorted(cuts, key=lambda c: (len(c.leaves), c.leaves, c.truth)):
        key = (cut.leaves, cut.truth)
        if key in seen:
            continue
        seen.add(key)
        result.append(cut)
        if len(result) >= limit:
            break
    return result

def A_compute_fanouts(outputs: Sequence[A_Literal], nodes: A_AndTable) -> Dict[A_Var, int]:
    fanouts: Dict[A_Var, int] = {}
    for lit in outputs:
        fanouts[lit >> 1] = fanouts.get(lit >> 1, 0) + 1
    for a, b in nodes.values():
        fanouts[a >> 1] = fanouts.get(a >> 1, 0) + 1
        fanouts[b >> 1] = fanouts.get(b >> 1, 0) + 1
    return fanouts

def A_cone_nodes(root_var: A_Var, leaves: Set[A_Literal], nodes: A_AndTable) -> Optional[Set[A_Var]]:
    found: Set[A_Var] = set()

    def visit_lit(lit: A_Literal) -> bool:
        base = lit & ~1
        if base in leaves:
            return True
        var = lit >> 1
        pair = nodes.get(var)
        if pair is None:
            return False
        if var in found:
            return True
        found.add(var)
        return visit_lit(pair[0]) and visit_lit(pair[1])
    if not visit_lit(root_var << 1):
        return None
    return found

def A_compute_cut_candidates(outputs: Sequence[A_Literal], nodes: A_AndTable, input_count: int) -> Dict[A_Var, object]:
    fanouts = A_compute_fanouts(outputs, nodes)
    memo: Dict[A_Literal, List[A_Cut]] = {}

    def cuts_for_lit(lit: A_Literal) -> List[A_Cut]:
        cached = memo.get(lit)
        if cached is not None:
            return cached
        base = lit & ~1
        var = lit >> 1
        result: List[A_Cut] = []
        if lit < 2:
            memo[lit] = [A_Cut((), lit & 1)]
            return memo[lit]
        else:
            result.append(A_Cut((base,), A_truth_var(0, 1)))
            pair = nodes.get(var)
            if pair is not None:
                left_cuts = cuts_for_lit(pair[0])
                right_cuts = cuts_for_lit(pair[1])
                combined = []
                for c0 in left_cuts:
                    for c1 in right_cuts:
                        leaves = tuple(sorted(set(c0.leaves) | set(c1.leaves)))
                        if len(leaves) > 3:
                            continue
                        t0 = A_align_truth(c0.truth, c0.leaves, leaves)
                        t1 = A_align_truth(c1.truth, c1.leaves, leaves)
                        combined.append(A_Cut(leaves, t0 & t1))
                result.extend(A_unique_cuts(combined))
        if lit & 1:
            inverted = []
            for cut in result:
                inverted.append(A_Cut(cut.leaves, cut.truth ^ A_truth_mask(len(cut.leaves))))
            result = inverted
        memo[lit] = A_unique_cuts(result)
        return memo[lit]
    candidates: Dict[A_Var, object] = {}
    for var in sorted(nodes):
        best_gain = 0
        best_ast = None
        for cut in cuts_for_lit(var << 1):
            if len(cut.leaves) == 1 and cut.leaves[0] == var << 1:
                continue
            cone = A_cone_nodes(var, set(cut.leaves), nodes)
            if not cone:
                continue
            if any((fanouts.get(cone_var, 0) > 1 for cone_var in cone if cone_var != var)):
                continue
            lib = A_LIBRARIES[len(cut.leaves)].get(cut.truth)
            if lib is None:
                continue
            lib_cost, ast = lib
            gain = len(cone) - lib_cost
            if gain > best_gain:
                best_gain = gain
                best_ast = (cut.leaves, ast)
        if best_ast is not None and best_gain > 0:
            candidates[var] = best_ast
    return candidates

def A_build_from_ast(ast, leaf_lits: Sequence[A_Literal], builder: A_AigBuilder) -> A_Literal:
    kind = ast[0]
    if kind == 'const':
        return ast[1]
    if kind == 'var':
        return leaf_lits[ast[1]]
    if kind == 'not':
        return A_build_from_ast(ast[1], leaf_lits, builder) ^ 1
    return builder.mk_and(A_build_from_ast(ast[1], leaf_lits, builder), A_build_from_ast(ast[2], leaf_lits, builder))

def A_rebuild_once(aag: A_Aag, use_cuts: bool) -> Tuple[List[A_Literal], A_AndTable, int]:
    input_count = len(aag.inputs)
    builder = A_AigBuilder(input_count)
    input_map = {old_lit >> 1: index + 1 << 1 for index, old_lit in enumerate(aag.inputs)}
    old_nodes = {lhs >> 1: (a, b) for lhs, a, b in aag.ands}
    candidates = A_compute_cut_candidates(aag.outputs, old_nodes, input_count) if use_cuts else {}
    mapped_vars: Dict[A_Var, A_Literal] = dict(input_map)

    def map_lit(lit: A_Literal) -> A_Literal:
        if lit < 2:
            return lit
        mapped = mapped_vars.get(lit >> 1)
        if mapped is None:
            return lit
        return mapped ^ lit & 1
    for lhs, a, b in aag.ands:
        var = lhs >> 1
        default = builder.mk_and(map_lit(a), map_lit(b))
        candidate = candidates.get(var)
        if candidate is None:
            mapped_vars[var] = default
            continue
        leaves, ast = candidate
        leaf_lits = [map_lit(leaf) for leaf in leaves]
        replacement = A_build_from_ast(ast, leaf_lits, builder)
        mapped_vars[var] = replacement
    outputs = [map_lit(lit) for lit in aag.outputs]
    return (outputs, builder.nodes, input_count)

def A_write_aag(path: str, input_count: int, outputs: Sequence[A_Literal], nodes: A_AndTable) -> None:
    reachable: Set[A_Var] = set()
    order: List[A_Var] = []

    def visit(lit: A_Literal) -> None:
        var = lit >> 1
        if var <= input_count or var in reachable or var not in nodes:
            return
        a, b = nodes[var]
        visit(a)
        visit(b)
        reachable.add(var)
        order.append(var)
    for output in outputs:
        visit(output)
    renum = {old_var: input_count + index + 1 for index, old_var in enumerate(order)}

    def remap(lit: A_Literal) -> A_Literal:
        if lit < 2:
            return lit
        var = lit >> 1
        if var <= input_count:
            return lit
        return renum[var] << 1 | lit & 1
    final_outputs = [remap(output) for output in outputs]
    final_ands = []
    for old_var in order:
        a, b = nodes[old_var]
        ra, rb = (remap(a), remap(b))
        if ra > rb:
            ra, rb = (rb, ra)
        final_ands.append((renum[old_var] << 1, ra, rb))
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(path, 'w', encoding='ascii', newline='\n') as f:
        max_var = input_count + len(final_ands)
        f.write(f'aag {max_var} {input_count} 0 {len(final_outputs)} {len(final_ands)}\n')
        for index in range(input_count):
            f.write(f'{index + 1 << 1}\n')
        for output in final_outputs:
            f.write(f'{output}\n')
        for lhs, a, b in final_ands:
            f.write(f'{lhs} {a} {b}\n')

def A_to_aag(outputs: Sequence[A_Literal], nodes: A_AndTable, input_count: int) -> A_Aag:
    ands = [(var << 1, a, b) for var, (a, b) in sorted(nodes.items())]
    inputs = [index + 1 << 1 for index in range(input_count)]
    return A_Aag(inputs=inputs, outputs=list(outputs), ands=ands)

def A_optimize(aag: A_Aag) -> Tuple[List[A_Literal], A_AndTable, int]:
    current = aag
    best_outputs: List[A_Literal] = []
    best_nodes: A_AndTable = {}
    input_count = len(aag.inputs)
    best_count = 10 ** 18
    for round_index in range(5):
        outputs, nodes, input_count = A_rebuild_once(current, use_cuts=round_index >= 1)
        cleaned = A_to_aag(outputs, nodes, input_count)
        clean_outputs, clean_nodes, _ = A_rebuild_once(cleaned, use_cuts=False)
        count = len(clean_nodes)
        if count < best_count:
            best_count = count
            best_outputs, best_nodes = (clean_outputs, clean_nodes)
        if count >= len(current.ands) and round_index > 0:
            break
        current = A_to_aag(clean_outputs, clean_nodes, input_count)
    return (best_outputs, best_nodes, input_count)

def A_optimize_file(input_path: str, output_path: str) -> None:
    aag = A_parse_aag(input_path)
    if aag is None:
        directory = os.path.dirname(output_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        shutil.copyfile(input_path, output_path)
        return
    outputs, nodes, input_count = A_optimize(aag)
    A_write_aag(output_path, input_count, outputs, nodes)

def A_main(argv: Sequence[str]) -> int:
    if len(argv) != 3:
        print('usage: python3 optimizer.py input.aag output.aag', file=sys.stderr)
        return 2
    A_optimize_file(argv[1], argv[2])
    return 0

# ===== Embedded strategy B =====
import sys
from typing import Dict, List, Tuple, Optional, Union, Callable, Any

class B_Expr:
    """
    A simple expression representation for small Boolean functions used
    by the local rewriting engine.  Expressions are trees over the
    operations AND and NOT and refer to up to three leaf variables
    numbered 0, 1 and 2.  Instances of :class:`Expr` are either:

      * ``('var', i)`` where ``i`` in {0,1,2} indicating the i‑th leaf.
      * ``('not', expr)`` for logical negation of ``expr``.
      * ``('and', expr1, expr2)`` for logical conjunction of two sub‑expressions.

    This lightweight format is sufficient to rebuild small cuts in the
    AIG.  The optimiser converts these expressions back into AIG
    literals using :func:`build_expr`.
    """
    pass

class B_NodeInfo:
    """
    Captures information about a literal's function on at most three
    leaves.  The ``leaves`` attribute records the tuple of leaf
    literals in ascending order.  The ``truth`` attribute is an 8‑bit
    integer encoding the function's value for each assignment to up
    to three Boolean variables (bits represent assignments in
    lexicographic order).  The ``cost`` attribute counts the number
    of AND nodes in the subgraph computing the literal.  If
    ``overflow`` is True, the node depends on more than three leaves
    and thus is not considered for cut rewriting.
    """

    def __init__(self, leaves: Tuple[int, ...], truth: int, cost: int, overflow: bool=False) -> None:
        self.leaves = leaves
        self.truth = truth
        self.cost = cost
        self.overflow = overflow

class B_AIGParser:
    """Parse and hold data from an ASCII AIGER (.aag) file."""

    def __init__(self, path: str) -> None:
        self.path = path
        self.M = 0
        self.I = 0
        self.L = 0
        self.O = 0
        self.A = 0
        self.inputs: List[int] = []
        self.latches: List[Tuple[int, int]] = []
        self.outputs: List[int] = []
        self.ands: Dict[int, Tuple[int, int]] = {}
        self.symbol_lines: List[str] = []
        self.comment_lines: List[str] = []

    def parse(self) -> None:
        """Parse the AIGER file into internal structures."""
        with open(self.path, 'r') as f:
            lines = f.read().splitlines()
        if not lines:
            raise ValueError(f'Empty AIG file: {self.path}')
        header = lines[0].strip().split()
        if not header or header[0] not in ('aag', 'aig'):
            raise ValueError("Invalid AIGER header: expected 'aag' or 'aig'")
        if len(header) < 6:
            raise ValueError('Invalid AIGER header: expected 5 integers')
        self.M, self.I, self.L, self.O, self.A = map(int, header[1:6])
        idx = 1
        for _ in range(self.I):
            if idx >= len(lines):
                raise ValueError('Unexpected end of file while reading inputs')
            lit = int(lines[idx].strip())
            self.inputs.append(lit)
            idx += 1
        for _ in range(self.L):
            if idx >= len(lines):
                raise ValueError('Unexpected end of file while reading latches')
            parts = lines[idx].strip().split()
            if len(parts) != 2:
                raise ValueError('Latch line must contain two literals')
            curr_lit, next_lit = map(int, parts)
            self.latches.append((curr_lit, next_lit))
            idx += 1
        for _ in range(self.O):
            if idx >= len(lines):
                raise ValueError('Unexpected end of file while reading outputs')
            lit = int(lines[idx].strip())
            self.outputs.append(lit)
            idx += 1
        for _ in range(self.A):
            if idx >= len(lines):
                raise ValueError('Unexpected end of file while reading AND gates')
            parts = lines[idx].strip().split()
            if len(parts) != 3:
                raise ValueError('AND gate line must contain three literals')
            lhs, rhs0, rhs1 = map(int, parts)
            self.ands[lhs] = (rhs0, rhs1)
            idx += 1
        while idx < len(lines):
            line = lines[idx]
            if not line:
                idx += 1
                continue
            if line[0] == 'c':
                self.comment_lines.extend(lines[idx:])
                break
            if line[0] in {'i', 'l', 'o'}:
                self.symbol_lines.append(line)
            idx += 1

class B_AIGOptimizer:
    """
    Perform AIG optimisations combining constant propagation,
    structural hashing, simple algebraic rewrites and a limited
    DAG‑aware cut rewriting on up to three inputs.  The goal is to
    reduce the number of AND nodes while preserving the logical
    behaviour of the original network.

    The optimisation pipeline consists of several stages:

    * **Constant propagation and absorption** rules applied on the fly in
      :func:`make_and`.  These handle trivial identities such as
      ``x & 0 = 0``, ``x & 1 = x``, ``x & x = x`` and
      ``x & !x = 0``.  In addition, two simple algebraic identities
      inspired by ABC's rewrite engine are implemented:

        - **Absorption**: ``x & (x & z) → x & z``.
        - **Complement absorption**: ``x & !(x & z) → x & !z``.

    * **Structural hashing**.  Every time an AND of two literals is
      created, the pair of operands (ordered canonically) is used as
      a key into ``gate_map``.  If a gate with the same pair has
      already been built, the existing literal is reused.  This
      prevents duplication of identical subgraphs.

    * **Local cut rewriting** on up to three leaves.  After
      computing the candidate AND of two operands, the optimiser
      constructs a compact ``NodeInfo`` record containing (a) the set
      of leaf literals (up to three), (b) an 8‑bit truth table of the
      function on those leaves and (c) the cost in terms of AND
      nodes.  If the cut has at most three leaves and a precomputed
      library entry exists with a strictly smaller cost for the same
      truth table, the optimiser reconstructs a more efficient
      implementation using the leaves and the library's expression.

    * **Dead‑node elimination**.  Only nodes reachable from primary
      outputs or latch next‑state functions are rebuilt.  Unused AND
      gates in the original file do not appear in the new network.

    * **Renumbering and writing**.  After rebuilding and rewriting,
      all AND nodes are assigned consecutive variable indices and the
      entire AIG is written in the ASCII AIGER format.

    The optimiser relies solely on the Python standard library and
    raises the recursion limit at instantiation to handle deeply
    nested networks.  It endeavours to strike a balance between
    effectiveness and runtime overhead.
    """

    def __init__(self, parser: B_AIGParser) -> None:
        self.parser = parser
        self.input_map: Dict[int, int] = {}
        self.latch_curr_map: Dict[int, int] = {}
        self.visited: Dict[int, int] = {}
        self.gate_map: Dict[Tuple[int, int], int] = {}
        self.new_nodes: Dict[int, Tuple[int, int]] = {}
        self.next_var: int = 0
        self.LIT_ZERO = 0
        self.LIT_ONE = 1
        self.info_map: Dict[int, 'NodeInfo'] = {}
        self.library: Dict[int, Tuple[int, B_Expr]] = self._build_library()
        sys.setrecursionlimit(100000)

    def _build_library(self) -> Dict[int, Tuple[int, B_Expr]]:
        """Precompute minimal expressions for all 3‑input Boolean functions."""

        def complement(tt: int) -> int:
            return tt ^ 255
        best: Dict[int, Tuple[int, B_Expr]] = {}
        functions_by_cost: Dict[int, List[Tuple[int, B_Expr]]] = {}
        best[0] = (0, None)
        var_tts = [170, 204, 240]
        for idx, tt in enumerate(var_tts):
            best[tt] = (0, ('var', idx))
        functions_by_cost[0] = []
        for tt, (c, expr) in best.items():
            if c == 0:
                functions_by_cost.setdefault(0, []).append((tt, expr))
        max_cost = 3
        for target_cost in range(1, max_cost + 1):
            functions_by_cost[target_cost] = []
            for cost_a in range(0, target_cost):
                cost_b = target_cost - 1 - cost_a
                if cost_a > cost_b:
                    continue
                for tt_a, expr_a in functions_by_cost.get(cost_a, []):
                    cost_a_val = best[tt_a][0]
                    for inv_a in (False, True):
                        tt_a_effective = complement(tt_a) if inv_a else tt_a
                        expr_a_effective: B_Expr
                        if inv_a:
                            expr_a_effective = ('not', expr_a) if expr_a is not None else ('not', None)
                        else:
                            expr_a_effective = expr_a
                        for tt_b, expr_b in functions_by_cost.get(cost_b, []):
                            if cost_a == cost_b and tt_a > tt_b:
                                continue
                            cost_b_val = best[tt_b][0]
                            for inv_b in (False, True):
                                tt_b_effective = complement(tt_b) if inv_b else tt_b
                                expr_b_effective: B_Expr
                                if inv_b:
                                    expr_b_effective = ('not', expr_b) if expr_b is not None else ('not', None)
                                else:
                                    expr_b_effective = expr_b
                                new_tt = tt_a_effective & tt_b_effective
                                new_cost = cost_a_val + cost_b_val + 1
                                existing = best.get(new_tt)
                                if existing is not None and existing[0] <= new_cost:
                                    continue
                                new_expr: B_Expr = ('and', expr_a_effective, expr_b_effective)
                                best[new_tt] = (new_cost, new_expr)
                                functions_by_cost[target_cost].append((new_tt, new_expr))
        return best

    def build_maps(self) -> None:
        """Assign new literals to primary inputs and latches."""
        for i, old_lit in enumerate(self.parser.inputs, start=1):
            new_lit = 2 * i
            self.input_map[old_lit] = new_lit
        base = self.parser.I
        for i, (old_curr, _next) in enumerate(self.parser.latches, start=1):
            new_lit = 2 * (base + i)
            self.latch_curr_map[old_curr] = new_lit
        self.next_var = self.parser.I + self.parser.L + 1

    def rebuild_literal(self, lit: int) -> int:
        """Recursively rebuild a literal from the original graph into the new graph.

        This function returns the new literal corresponding to the given
        original literal.  It performs constant propagation, structural
        hashing, and applies local rewrite rules as described in
        `make_and`.  Results are memoised in `self.visited`.
        """
        if lit in self.visited:
            return self.visited[lit]
        if lit == self.LIT_ZERO or lit == self.LIT_ONE:
            self.visited[lit] = lit
            return lit
        if lit & 1:
            pos = lit ^ 1
            pos_new = self.rebuild_literal(pos)
            new_lit = pos_new ^ 1
            self.visited[lit] = new_lit
            return new_lit
        if lit in self.input_map:
            new_lit = self.input_map[lit]
            self.visited[lit] = new_lit
            return new_lit
        if lit in self.latch_curr_map:
            new_lit = self.latch_curr_map[lit]
            self.visited[lit] = new_lit
            return new_lit
        rhs = self.parser.ands.get(lit)
        if rhs is None:
            self.visited[lit] = self.LIT_ZERO
            return self.LIT_ZERO
        left, right = rhs
        new_left = self.rebuild_literal(left)
        new_right = self.rebuild_literal(right)
        new_lit = self.make_and(new_left, new_right)
        self.visited[lit] = new_lit
        return new_lit

    def _rewrite_absorption(self, x: int, y: int) -> Optional[int]:
        """Implement simple absorption rules.

        Return a rewritten literal if a rewrite applies, or None otherwise.

        The rules are:
        - x & (x & z) = x & z  → return the literal representing (x & z)
        - x & ~(x & z) = x & ~z → return make_and(x, ~z)

        This helper attempts to match the pattern where `y` is either
        (x & z) or ~(x & z).  If a match is found, it returns the
        appropriate replacement.  Otherwise returns None.
        """
        if not y & 1:
            var = y >> 1
            children = self.new_nodes.get(var)
            if children is not None:
                c0, c1 = children
                if x == c0 or x == c1:
                    return y
        else:
            pos = y ^ 1
            var = pos >> 1
            children = self.new_nodes.get(var)
            if children is not None:
                c0, c1 = children
                if x == c0 or x == c1:
                    other = c1 if x == c0 else c0
                    not_other = other ^ 1
                    return self.make_and(x, not_other)
        return None

    def make_and(self, x: int, y: int, allow_rewrite: bool=True) -> int:
        """Create (or reuse) an AND of two literals with optimisations.

        Performs constant propagation, applies simple absorption rules,
        optionally applies local cut rewriting using the precomputed
        library for up to three inputs, and ensures structural hashing.

        Parameters
        ----------
        x, y : int
            Input literals to be ANDed.  Literals may be odd to
            indicate inversion.
        allow_rewrite : bool, optional
            If False, local cut rewriting is disabled for this call.
            This is used internally when expanding library expressions
            to avoid infinite recursion.  Structural hashing and
            constant propagation still apply.

        Returns
        -------
        int
            The literal representing the AND of ``x`` and ``y``.
        """
        if x == self.LIT_ZERO or y == self.LIT_ZERO:
            return self.LIT_ZERO
        if x == self.LIT_ONE:
            return y
        if y == self.LIT_ONE:
            return x
        if x == y:
            return x
        if x == y ^ 1:
            return self.LIT_ZERO
        if x > y:
            x, y = (y, x)
        rewritten = self._rewrite_absorption(x, y)
        if rewritten is not None:
            return rewritten
        if allow_rewrite:
            new_lit = self._rewrite_small_cut(x, y)
            if new_lit is not None:
                return new_lit
        key = (x, y)
        existing = self.gate_map.get(key)
        if existing is not None:
            return existing
        var = self.next_var
        self.next_var += 1
        lit = var * 2
        self.gate_map[key] = lit
        self.new_nodes[var] = (x, y)
        info = self._compute_node_info(lit)
        self.info_map[lit] = info
        return lit

    def _get_node_info(self, lit: int) -> B_NodeInfo:
        """Retrieve the NodeInfo for a literal, computing it if needed.

        For odd literals the NodeInfo of the positive literal is
        returned and the truth table is complemented.  Constant
        literals and primary inputs/latches have predefined NodeInfo.
        """
        if lit == self.LIT_ZERO:
            info = B_NodeInfo((), 0, 0, False)
            return info
        if lit == self.LIT_ONE:
            info = B_NodeInfo((), 255, 0, False)
            return info
        if lit & 1:
            pos_lit = lit ^ 1
            info = self._get_node_info(pos_lit)
            return B_NodeInfo(info.leaves, info.truth ^ 255, info.cost, info.overflow)
        existing = self.info_map.get(lit)
        if existing is not None:
            return existing
        var = lit // 2
        if var >= 1 and var <= self.parser.I:
            info = B_NodeInfo((lit,), 170, 0, False)
            self.info_map[lit] = info
            return info
        if var > self.parser.I and var <= self.parser.I + self.parser.L:
            info = B_NodeInfo((lit,), 170, 0, False)
            self.info_map[lit] = info
            return info
        return self._compute_node_info(lit)

    def _compute_node_info(self, lit: int) -> B_NodeInfo:
        """Compute NodeInfo for an even literal representing an AND node.

        This function determines the set of leaf literals (up to three)
        and the 8‑bit truth table for the function of this literal.
        It also accumulates the cost of computing this node based on
        its children's costs.  If the support exceeds three leaves,
        ``overflow`` is set to True.
        """
        assert lit % 2 == 0, 'NodeInfo should be computed for positive literals'
        if lit in self.info_map:
            return self.info_map[lit]
        var = lit // 2
        if var >= 1 and var <= self.parser.I + self.parser.L:
            info = B_NodeInfo((lit,), 170, 0, False)
            self.info_map[lit] = info
            return info
        children = self.new_nodes.get(var)
        if children is None:
            info = B_NodeInfo((), 0, 0, False)
            self.info_map[lit] = info
            return info
        left_lit, right_lit = children
        left_info = self._get_node_info(left_lit)
        right_info = self._get_node_info(right_lit)
        if left_info.overflow or right_info.overflow:
            info = B_NodeInfo(left_info.leaves + right_info.leaves, 0, left_info.cost + right_info.cost + 1, True)
            self.info_map[lit] = info
            return info
        leaves_union = tuple(sorted(set(left_info.leaves) | set(right_info.leaves)))
        if len(leaves_union) > 3:
            info = B_NodeInfo(leaves_union, 0, left_info.cost + right_info.cost + 1, True)
            self.info_map[lit] = info
            return info
        aligned_left = self._align_truth(left_info.truth, left_info.leaves, leaves_union)
        aligned_right = self._align_truth(right_info.truth, right_info.leaves, leaves_union)
        new_truth = aligned_left & aligned_right
        new_cost = left_info.cost + right_info.cost + 1
        info = B_NodeInfo(leaves_union, new_truth, new_cost, False)
        self.info_map[lit] = info
        return info

    def _align_truth(self, child_truth: int, child_leaves: Tuple[int, ...], union_leaves: Tuple[int, ...]) -> int:
        """Align a child's truth table to the variable order of union leaves.

        ``child_truth`` is an 8‑bit integer encoding the truth table
        for the child's function on ``len(child_leaves)`` variables,
        where the variables are ordered as listed in ``child_leaves``.
        The union of leaves ``union_leaves`` defines up to three
        variables.  This function returns an 8‑bit truth table where
        variables are ordered according to ``union_leaves``.
        """
        if not child_leaves:
            return child_truth
        pos_map = {leaf: idx for idx, leaf in enumerate(union_leaves)}
        new_truth = 0
        for assignment in range(8):
            child_assignment = 0
            for child_pos, leaf in enumerate(child_leaves):
                union_pos = pos_map[leaf]
                bit = assignment >> union_pos & 1
                child_assignment |= bit << child_pos
            bit_val = child_truth >> child_assignment & 1
            new_truth |= bit_val << assignment
        return new_truth

    def _rewrite_small_cut(self, x: int, y: int) -> Optional[int]:
        """Attempt to rewrite the AND of two literals using the 3‑input library.

        Given two literals ``x`` and ``y`` (already simplified and
        ordered), this function constructs a temporary NodeInfo for
        their conjunction.  If the function depends on at most three
        distinct leaves and the library contains a representation with
        strictly smaller cost, a new network implementing the library
        expression is built and returned.  Otherwise returns None.
        """
        info_x = self._get_node_info(x)
        info_y = self._get_node_info(y)
        if info_x.overflow or info_y.overflow:
            return None
        leaves_union = tuple(sorted(set(info_x.leaves) | set(info_y.leaves)))
        if len(leaves_union) > 3:
            return None
        aligned_x = self._align_truth(info_x.truth, info_x.leaves, leaves_union)
        aligned_y = self._align_truth(info_y.truth, info_y.leaves, leaves_union)
        new_truth = aligned_x & aligned_y
        candidate_cost = info_x.cost + info_y.cost + 1
        entry = self.library.get(new_truth)
        if entry is None:
            return None
        lib_cost, lib_expr = entry
        if lib_cost >= candidate_cost:
            return None

        def build_expr(expr: B_Expr, leaves: Tuple[int, ...]) -> int:
            if expr is None:
                return self.LIT_ZERO
            op = expr[0]
            if op == 'var':
                idx = expr[1]
                if idx >= len(leaves):
                    return self.LIT_ZERO
                return leaves[idx]
            elif op == 'not':
                sub = build_expr(expr[1], leaves)
                return sub ^ 1
            elif op == 'and':
                left_expr = expr[1]
                right_expr = expr[2]
                left_lit = build_expr(left_expr, leaves)
                right_lit = build_expr(right_expr, leaves)
                return self.make_and(left_lit, right_lit, allow_rewrite=False)
            else:
                raise AssertionError(f'Unknown expr node {expr}')
        new_lit = build_expr(lib_expr, leaves_union)
        key = (x, y)
        self.gate_map[key] = new_lit
        new_info = B_NodeInfo(leaves_union, new_truth, lib_cost, False)
        self.info_map[new_lit] = new_info
        return new_lit

    def optimise(self) -> Tuple[int, List[int], List[Tuple[int, int]], List[int], List[Tuple[int, int]]]:
        """Perform optimisation and return the new AIG components.

        Returns a tuple containing:
          - new_M: maximum variable index
          - new_inputs: list of new input literals
          - new_latches: list of (current_lit, next_lit) pairs
          - new_outputs: list of output literals
          - new_ands: list of (lhs, rhs0, rhs1) AND definitions sorted by lhs
        """
        self.build_maps()
        new_outputs: List[int] = []
        for out_lit in self.parser.outputs:
            new_outputs.append(self.rebuild_literal(out_lit))
        new_latches: List[Tuple[int, int]] = []
        for old_curr, old_next in self.parser.latches:
            curr_new = self.latch_curr_map[old_curr]
            next_new = self.rebuild_literal(old_next)
            new_latches.append((curr_new, next_new))
        new_inputs = [2 * i for i in range(1, self.parser.I + 1)]
        reachable_vars: set = set()
        stack: List[int] = []
        for lit in new_outputs:
            stack.append(lit)
        for _, next_lit in new_latches:
            stack.append(next_lit)
        while stack:
            lit = stack.pop()
            if lit & 1:
                lit = lit ^ 1
            var = lit // 2
            if var <= self.parser.I + self.parser.L:
                continue
            if var in reachable_vars:
                continue
            reachable_vars.add(var)
            children = self.new_nodes.get(var)
            if children is not None:
                c0, c1 = children
                stack.append(c0)
                stack.append(c1)
        reachable_list = sorted(reachable_vars)
        num_and = len(reachable_list)
        new_M = self.parser.I + self.parser.L + num_and
        var_map: Dict[int, int] = {}
        for new_var_index, var in enumerate(reachable_list, start=self.parser.I + self.parser.L + 1):
            var_map[var] = new_var_index

        def remap_lit(lit: int) -> int:
            if lit == self.LIT_ZERO or lit == self.LIT_ONE:
                return lit
            inv = lit & 1
            pos_lit = lit ^ inv
            var = pos_lit // 2
            if var > self.parser.I + self.parser.L:
                if var in var_map:
                    new_var = var_map[var]
                    pos_mapped = new_var * 2
                else:
                    pos_mapped = self.LIT_ZERO
            else:
                pos_mapped = pos_lit
            return pos_mapped ^ inv
        new_ands: List[Tuple[int, int, int]] = []
        for var in reachable_list:
            new_var_index = var_map[var]
            lhs = new_var_index * 2
            rhs0_old, rhs1_old = self.new_nodes[var]
            rhs0 = remap_lit(rhs0_old)
            rhs1 = remap_lit(rhs1_old)
            new_ands.append((lhs, rhs0, rhs1))
            old_lit = var * 2
            new_lit = lhs
            if old_lit in self.info_map:
                self.info_map[new_lit] = self.info_map[old_lit]

        def remap_lit(lit: int) -> int:
            if lit == self.LIT_ZERO or lit == self.LIT_ONE:
                return lit
            inv = lit & 1
            pos_lit = lit ^ inv
            var = pos_lit // 2
            if var > self.parser.I + self.parser.L:
                if var in var_map:
                    new_var = var_map[var]
                    new_lit = new_var * 2
                else:
                    new_lit = self.LIT_ZERO
            else:
                new_lit = pos_lit
            return new_lit ^ inv
        new_outputs_mapped = [remap_lit(lit) for lit in new_outputs]
        new_latches_mapped: List[Tuple[int, int]] = []
        for curr_lit, next_lit in new_latches:
            new_next = remap_lit(next_lit)
            new_latches_mapped.append((curr_lit, new_next))
        return (new_M, new_inputs, new_latches_mapped, new_outputs_mapped, new_ands)

    def write_aig(self, output_path: str, new_M: int, new_inputs: List[int], new_latches: List[Tuple[int, int]], new_outputs: List[int], new_ands: List[Tuple[int, int, int]]) -> None:
        """Write the optimised AIG to the specified output file in .aag format."""
        with open(output_path, 'w') as f:
            f.write(f'aag {new_M} {self.parser.I} {self.parser.L} {self.parser.O} {len(new_ands)}\n')
            for lit in new_inputs:
                f.write(f'{lit}\n')
            for curr_lit, next_lit in new_latches:
                f.write(f'{curr_lit} {next_lit}\n')
            for lit in new_outputs:
                f.write(f'{lit}\n')
            for lhs, rhs0, rhs1 in new_ands:
                f.write(f'{lhs} {rhs0} {rhs1}\n')
            for line in self.parser.symbol_lines:
                f.write(f'{line}\n')
            for line in self.parser.comment_lines:
                f.write(f'{line}\n')

def B_main(argv: List[str]) -> None:
    if len(argv) != 3:
        print('Usage: python3 optimizer.py <input.aag> <output.aag>', file=sys.stderr)
        return
    input_path, output_path = (argv[1], argv[2])
    parser = B_AIGParser(input_path)
    try:
        parser.parse()
    except Exception as e:
        print(f'Error parsing input file: {e}', file=sys.stderr)
        sys.exit(1)
    optimiser = B_AIGOptimizer(parser)
    new_M, new_inputs, new_latches, new_outputs, new_ands = optimiser.optimise()
    optimiser.write_aig(output_path, new_M, new_inputs, new_latches, new_outputs, new_ands)

# ===== Portfolio driver =====


def _validate_aag(path: str) -> int:
    with open(path, "r", encoding="ascii", errors="strict") as f:
        lines = [line.strip() for line in f if line.strip()]
    if not lines:
        raise ValueError("empty AAG")
    h = lines[0].split()
    if len(h) < 6 or h[0] != "aag":
        raise ValueError("invalid AAG header")
    M, I, L, O, A = map(int, h[1:6])
    need = 1 + I + L + O + A
    if len(lines) < need:
        raise ValueError("truncated AAG")
    p = 1
    inputs = []
    for _ in range(I):
        lit = int(lines[p]); p += 1
        if lit <= 0 or (lit & 1):
            raise ValueError("invalid input literal")
        inputs.append(lit)
    latches = []
    for _ in range(L):
        parts = lines[p].split(); p += 1
        if len(parts) < 2:
            raise ValueError("invalid latch")
        cur, nxt = int(parts[0]), int(parts[1])
        if cur <= 0 or (cur & 1):
            raise ValueError("invalid latch current literal")
        latches.append((cur, nxt))
    outputs = [int(lines[p+i]) for i in range(O)]; p += O
    ands = {}
    for _ in range(A):
        parts = lines[p].split(); p += 1
        if len(parts) != 3:
            raise ValueError("invalid AND line")
        lhs, r0, r1 = map(int, parts)
        if lhs <= 0 or (lhs & 1) or lhs in ands:
            raise ValueError("invalid AND lhs")
        ands[lhs] = (r0, r1)
    defined = set(inputs) | {x for x, _ in latches} | set(ands)
    if defined and max(x >> 1 for x in defined) > M:
        raise ValueError("M too small")
    refs = outputs + [n for _, n in latches]
    for r0, r1 in ands.values(): refs.extend((r0, r1))
    for lit in refs:
        if lit < 0 or (lit > 1 and (lit & ~1) not in defined):
            raise ValueError("undefined literal")
    return A


def optimize_file(input_path: str, output_path: str) -> None:
    import tempfile, shutil, os, time
    out_dir = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(out_dir, exist_ok=True)
    candidates = []
    with tempfile.TemporaryDirectory(prefix="aigopt_") as td:
        pa = os.path.join(td, "a.aag")
        pb = os.path.join(td, "b.aag")
        try:
            A_optimize_file(input_path, pa)
            candidates.append((_validate_aag(pa), pa, "A"))
        except Exception:
            pass
        try:
            parser = B_AIGParser(input_path)
            parser.parse()
            opt = B_AIGOptimizer(parser)
            vals = opt.optimise()
            opt.write_aig(pb, *vals)
            candidates.append((_validate_aag(pb), pb, "B"))
        except Exception:
            pass
        if not candidates:
            raise RuntimeError("both embedded optimizers failed")
        candidates.sort(key=lambda x: (x[0], x[2]))
        shutil.copyfile(candidates[0][1], output_path)


def main(argv=None) -> int:
    argv = sys.argv if argv is None else argv
    if len(argv) != 3:
        print("usage: python3 optimizer.py input.aag output.aag", file=sys.stderr)
        return 2
    try:
        optimize_file(argv[1], argv[2])
    except Exception as exc:
        print(f"optimizer error: {exc}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())


import sys

# ... (سایر کدهای فایل)

def main(argv=None) -> int:
    # اگر آرگومان‌ها از خط فرمان داده شده‌اند
    if argv is None:
        argv = sys.argv
    
    # بررسی تعداد آرگومان‌ها (نام اسکریپت + فایل ورودی + فایل خروجی)
    if len(argv) != 3:
        print("Usage: python3 optimizer.py <input_path> <output_path>", file=sys.stderr)
        return 2
    
    input_path = argv[1]
    output_path = argv[2]
    
    # در صورتی که اسکریپت از stdin می‌خواند، محتوا را از فایل بخوانید و به تابع اصلی پاس دهید
    # یا اگر تابع اصلی شما مستقیماً مسیر را می‌گیرد، از متغیرهای بالا استفاده کنید.
    # مثال برای فایل‌هایی که با خواندن فایل کار می‌کنند:
    try:
        # اگر تابع اصلی شما ورودی/خروجی را به صورت مسیر می‌گیرد:
        # optimize_file(input_path, output_path)
        
        # اگر تابع اصلی شما محتوا را می‌گیرد:
        with open(input_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # جایگزین کنید با منطق اصلی اسکریپت خودتان
        # result = your_optimization_function(content)
        
        # with open(output_path, 'w', encoding='utf-8') as f:
        #     f.write(result)
        
        # نکته: برای optimizer1.py که تابع optimize_file را دارد:
        optimize_file(input_path, output_path)
        
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
