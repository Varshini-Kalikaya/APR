"""Input domains for the differential-testing oracle (PROTOCOL_V2 5.7). Standard library only: this
file is copied into the sandbox next to the harness.

Each domain has
- ``doc``     the explicit domain (types, ranges, preconditions), for human approval;
- ``gen``     rng -> spec, a JSON-serialisable description of ONE input (seeded ``random.Random``);
- ``build``   (spec, Node) -> list of call arguments, built FRESH for every call, so mutation by one
              call can never leak into another (this is the "copy inputs before each call" rule);
- ``canon``   (output, args) -> plain data (generators -> lists, nodes -> their values); default identity;
- ``compare`` "eq" (Python ``==``, as the original tests), "approx_eps" (``pytest.approx`` with
              ``abs`` = the epsilon argument, as test_sqrt), or a PROPERTY name where several answers
              are valid: "topo" (topological_ordering), "lcs" (longest_common_subsequence);
- ``max_distinct`` (optional) number of distinct inputs the domain holds, when it is below 200.
"""
from __future__ import annotations

import string
from typing import Any, Callable, Dict, List

MISSING = "<missing>"


# =========================================================================== helpers

def _nodes(n: int, Node) -> List[Any]:
    """n fresh nodes with value i and fresh (never shared) list attributes."""
    out = []
    for i in range(n):
        node = Node(i)
        node.successor = None
        node.successors, node.predecessors, node.incoming_nodes, node.outgoing_nodes = [], [], [], []
        out.append(node)
    return out


def _digraph(rng, n_max: int, p_choices=(0.15, 0.3, 0.5)) -> Dict[str, Any]:
    n = rng.randint(1, n_max)
    p = rng.choice(p_choices)
    edges = [[i, j] for i in range(n) for j in range(n) if i != j and rng.random() < p]
    return {"n": n, "edges": edges, "start": rng.randrange(n), "goal": rng.randrange(n)}


def _dag_order(rng, n: int, p: float) -> List[List[int]]:
    """Edges (u, v) of a DAG: a random permutation fixes the order, edges only go forward in it."""
    perm = list(range(n))
    rng.shuffle(perm)
    return [[perm[a], perm[b]] for a in range(n) for b in range(a + 1, n) if rng.random() < p]


def _search_build(spec, Node):
    nodes = _nodes(spec["n"], Node)
    for u, v in spec["edges"]:
        nodes[u].successors.append(nodes[v])
    return [nodes[spec["start"]], nodes[spec["goal"]]]


def _balanced(rng, pairs: int) -> str:
    s, open_, left = [], 0, pairs
    while left or open_:
        if left and (not open_ or rng.random() < 0.5):
            s.append("(")
            open_ += 1
            left -= 1
        else:
            s.append(")")
            open_ -= 1
    return "".join(s)


def _rpn(rng, depth: int) -> List[Any]:
    if depth == 0 or rng.random() < 0.3:
        return [float(rng.randint(1, 9))]
    return _rpn(rng, depth - 1) + _rpn(rng, depth - 1) + [rng.choice("+-*/")]


def _nested(rng, depth: int) -> List[Any]:
    out: List[Any] = []
    for _ in range(rng.randint(0, 4)):
        if depth < 3 and rng.random() < 0.35:
            out.append(_nested(rng, depth + 1))
        else:
            out.append(rng.randint(0, 9))
    return out


def _k_sorted(rng) -> Dict[str, Any]:
    n = rng.randint(0, 12)
    k = rng.randint(0, n)
    base = sorted(rng.sample(range(100), n))
    while True:
        keyed = sorted(range(n), key=lambda i: i + rng.uniform(0, k + 0.999))
        arr = [base[i] for i in keyed]
        if all(abs(pos - base.index(v)) <= k for pos, v in enumerate(arr)):
            return {"arr": arr, "k": k}


def _palindrome(rng) -> List[int]:
    """60 %: uniform digits; 40 %: 9-heavy digits (each 9 with probability 0.8), so carries through
    runs of 9s, including all-9 palindromes, are well represented."""
    n = rng.randint(1, 7)
    heavy = rng.random() < 0.4
    digit = (lambda lo: 9 if rng.random() < 0.8 else rng.randint(lo, 8)) if heavy else (lambda lo: rng.randint(lo, 9))
    half = [digit(1)] + [digit(0) for _ in range((n + 1) // 2 - 1)]
    return half + half[: n // 2][::-1]


def _next_perm(rng) -> List[int]:
    while True:
        perm = rng.sample(range(10), rng.randint(2, 7))
        if any(perm[i] < perm[i + 1] for i in range(len(perm) - 1)):
            return perm


def _linked(values: List[int], Node, cycle_to=None):
    """Linked list node_0 -> node_1 -> ... (successor); optional cycle back to index cycle_to."""
    nodes = _nodes(len(values), Node)
    for node, v in zip(nodes, values):
        node.value = v
    for a, b in zip(nodes, nodes[1:]):
        a.successor = b
    if cycle_to is not None and nodes:
        nodes[-1].successor = nodes[cycle_to]
    return nodes


def _list_from(head, limit: int) -> Any:
    """Values along .successor from head, at most ``limit`` nodes (a longer walk means a cycle)."""
    out, node = [], head
    while node is not None:
        if len(out) >= limit:
            return ["<cycle>"] + out
        out.append(getattr(node, "value", MISSING))
        node = getattr(node, "successor", None)
    return out


def _wrap_gen(rng) -> List[Any]:
    """Words strictly shorter than cols (the reference loops forever otherwise)."""
    cols = rng.randint(2, 20)
    text = " ".join("".join(rng.choice(string.ascii_lowercase) for _ in range(rng.randint(1, min(10, cols - 1))))
                    for _ in range(rng.randint(0, 15)))
    return [text, cols]


def _lengths_canon(out, args):
    n = args[0]
    res = {}
    for i in range(n):
        for j in range(n):
            try:
                res[(i, j)] = out[(i, j)]
            except Exception:  # noqa: BLE001 - a missing key is a different answer, not a crash
                res[(i, j)] = MISSING
    return res


def _spl_build(spec, Node):
    nodes = _nodes(spec["n"], Node)
    length_by_edge = {}
    for u, v, w in spec["edges"]:
        nodes[u].successors.append(nodes[v])
        length_by_edge[(nodes[u], nodes[v])] = w
    return [length_by_edge, nodes[spec["start"]], nodes[spec["goal"]]]


def _spl_gen(rng):
    g = _digraph(rng, 7, (0.25, 0.4))
    g["edges"] = [[u, v, rng.randint(0, 10)] for u, v in g["edges"]]
    return g


def _mst_gen(rng):
    n = rng.randint(2, 7)
    order = list(range(1, n + 1))
    rng.shuffle(order)
    pairs = set()
    for i in range(1, n):  # random spanning tree first, so the graph is connected
        u, v = order[i], order[rng.randrange(i)]
        pairs.add((min(u, v), max(u, v)))
    for u in range(1, n + 1):
        for v in range(u + 1, n + 1):
            if rng.random() < 0.4:
                pairs.add((u, v))
    pairs = sorted(pairs)
    rng.shuffle(pairs)
    weights = rng.sample(range(1, 100), len(pairs))
    return [[u, v, w] for (u, v), w in zip(pairs, weights)]


def _topo_gen(rng):
    n = rng.randint(1, 8)
    edges = _dag_order(rng, n, 0.35)
    listed = list(range(n))
    rng.shuffle(listed)
    return {"n": n, "edges": edges, "listed": listed}


def _topo_build(spec, Node):
    nodes = _nodes(spec["n"], Node)
    for u, v in spec["edges"]:
        nodes[u].outgoing_nodes.append(nodes[v])
        nodes[v].incoming_nodes.append(nodes[u])
    return [[nodes[i] for i in spec["listed"]]]


def _paths_gen(rng):
    """DAG whose FIRST node in the random order is the source; every other node gets at least one
    incoming edge from an earlier node, so every edge start is the source or some edge's end (the
    reference raises KeyError otherwise)."""
    n = rng.randint(2, 7)
    names = list("ABCDEFG"[:n])
    rng.shuffle(names)
    pairs = {(a, b) for a in range(n) for b in range(a + 1, n) if rng.random() < 0.45}
    pairs |= {(rng.randrange(b), b) for b in range(1, n) if not any(q == b for _, q in pairs)}
    edges = [[names[a], names[b], rng.randint(-5, 10)] for a, b in sorted(pairs)]
    rng.shuffle(edges)
    return {"source": names[0], "edges": edges}


def _lengths_gen(rng):
    n = rng.randint(1, 6)
    return {"n": n, "edges": [[u, v, rng.randint(-5, 10)] for u, v in _dag_order(rng, n, 0.4)]}


def _shunting(rng):
    m = rng.randint(0, 5)
    if m == 0:
        return [] if rng.random() < 0.3 else [rng.randint(1, 50)]
    toks: List[Any] = [rng.randint(1, 50)]
    for _ in range(m):
        toks += [rng.choice("+-*/"), rng.randint(1, 50)]
    return toks


def _sqrt_gen(rng):
    x = rng.randint(1, 1000) if rng.random() < 0.5 else round(rng.uniform(0.5, 1000.0), 3)
    return [x, rng.choice([0.5, 0.1, 0.01, 0.001])]


def _identity(out, args):
    return out


def _as_list(out, args):
    """Generators and other iterables become lists (at most 100,000 items)."""
    if isinstance(out, (list, tuple, str, dict, set)) or out is None or isinstance(out, (int, float)):
        return out
    items = []
    for x in out:
        items.append(x)
        if len(items) > 100_000:
            raise OverflowError("iterable longer than 100,000 items")
    return items


def _values(out, args):
    return [getattr(n, "value", MISSING) for n in _as_list(out, args)]


# =========================================================================== the 40 domains

def D(doc: str, gen: Callable, build: Callable = None, canon: Callable = _identity,
      compare: str = "eq", max_distinct: int = None) -> Dict[str, Any]:
    return {"doc": doc, "gen": gen, "build": build or (lambda spec, Node: list(spec)),
            "canon": canon, "compare": compare, "max_distinct": max_distinct}


DOMAINS: Dict[str, Dict[str, Any]] = {
    "bitcount": D("n: int, 0 <= n <= 2**20 (non-negative).", lambda r: [r.randint(0, 2 ** 20)]),
    "breadth_first_search": D(
        "Directed graph of 1-8 Node objects (successors lists, edge probability 0.15/0.3/0.5, no self "
        "loops, cycles allowed); startnode and goalnode are random nodes of it (may be equal). Output bool.",
        lambda r: _digraph(r, 8), _search_build),
    "bucketsort": D("k: int 1-20; arr: list of 0-20 ints, each in [0, k).",
                    lambda r: (lambda k: [[r.randint(0, k - 1) for _ in range(r.randint(0, 20))], k])(r.randint(1, 20))),
    "depth_first_search": D("Same graph domain as breadth_first_search. Output bool.",
                            lambda r: _digraph(r, 8), _search_build),
    "detect_cycle": D(
        "Singly linked list of 1-25 Node objects (successor); with probability 0.5 the last node points "
        "back to a random node of the list (itself included), else to None. Argument: the head. Output bool.",
        lambda r: (lambda n: {"n": n, "cycle_to": r.randrange(n) if r.random() < 0.5 else None})(r.randint(1, 25)),
        lambda s, Node: [_linked(list(range(s["n"])), Node, s["cycle_to"])[0]]),
    "find_first_in_sorted": D("arr: SORTED (non-decreasing) list of 0-15 ints in 0-9, duplicates allowed; x: int in -1..10.",
                              lambda r: [sorted(r.randint(0, 9) for _ in range(r.randint(0, 15))), r.randint(-1, 10)]),
    "find_in_sorted": D("arr: STRICTLY increasing list of 0-15 distinct ints in 0-29 (so the answer is unique); x: int in -1..30.",
                        lambda r: [sorted(r.sample(range(30), r.randint(0, 15))), r.randint(-1, 30)]),
    "flatten": D("arr: nested list, depth <= 3, each list 0-4 items, leaves ints 0-9. Output compared as list(...).",
                 lambda r: [_nested(r, 0)], canon=_as_list),
    "gcd": D("a, b: ints in 0..10000.", lambda r: [r.randint(0, 10000), r.randint(0, 10000)]),
    "get_factors": D("n: int in 1..10000.", lambda r: [r.randint(1, 10000)]),
    "hanoi": D("height: int 0..9; start, end: two DIFFERENT pegs in {1, 2, 3}. Output: list of tuples.",
               lambda r: [r.randint(0, 9)] + r.sample([1, 2, 3], 2), max_distinct=60),
    "is_valid_parenthesization": D(
        "parens: string of '(' and ')', length 0-12; half are random strings, half balanced strings of 0-6 pairs.",
        lambda r: ["".join(r.choice("()") for _ in range(r.randint(0, 12)))] if r.random() < 0.5 else [_balanced(r, r.randint(0, 6))]),
    "kheapsort": D(
        "arr: 0-12 DISTINCT ints in 0-99 where every element is at most k positions from its sorted position; "
        "k: int 0..len(arr). Output compared as list(...).",
        lambda r: (lambda s: [s["arr"], s["k"]])(_k_sorted(r)), canon=_as_list),
    "knapsack": D("capacity: int 0-50; items: list of 0-8 [weight 1-20, value 0-50] lists.",
                  lambda r: [r.randint(0, 50), [[r.randint(1, 20), r.randint(0, 50)] for _ in range(r.randint(0, 8))]]),
    "kth": D("arr: 1-12 ints in 0-9 (duplicates allowed); k: int in 0..len(arr)-1.",
             lambda r: (lambda a: [a, r.randrange(len(a))])([r.randint(0, 9) for _ in range(r.randint(1, 12))])),
    "lcs_length": D("s, t: strings over {a, b, c}, length 0-8 each.",
                    lambda r: ["".join(r.choice("abc") for _ in range(r.randint(0, 8))) for _ in range(2)]),
    "levenshtein": D("source, target: strings over {a, b, c}, length 0-5 each (the reference is exponential).",
                     lambda r: ["".join(r.choice("abc") for _ in range(r.randint(0, 5))) for _ in range(2)]),
    "lis": D("arr: 0-12 DISTINCT ints in 0-49.", lambda r: [r.sample(range(50), r.randint(0, 12))]),
    "longest_common_subsequence": D(
        "a, b: strings over {a, b, c}, length 0-7. Several answers can be valid: PROPERTY = the output is a "
        "common subsequence of a and b with the reference's length.",
        lambda r: ["".join(r.choice("abc") for _ in range(r.randint(0, 7))) for _ in range(2)], compare="lcs"),
    "max_sublist_sum": D("arr: 0-12 ints in -10..10.", lambda r: [[r.randint(-10, 10) for _ in range(r.randint(0, 12))]]),
    "mergesort": D("arr: 0-15 ints in -20..20.", lambda r: [[r.randint(-20, 20) for _ in range(r.randint(0, 15))]]),
    "minimum_spanning_tree": D(
        "weight_by_edge: CONNECTED undirected graph on nodes 1..n (n 2-7), keys (u, v) with u < v, "
        "DISTINCT weights 1-99 (so the minimum spanning tree is unique). Output: set of edges.",
        _mst_gen, lambda s, Node: [{(u, v): w for u, v, w in s}]),
    "next_palindrome": D("digit_list: a PALINDROME of 1-7 digits, first digit 1-9 (list of ints); 40 % of the "
                         "inputs are 9-heavy (each digit 9 with probability 0.8).",
                         lambda r: [_palindrome(r)]),
    "next_permutation": D("perm: 2-7 DISTINCT ints in 0-9, NOT in descending order (a next permutation exists).",
                          lambda r: [_next_perm(r)]),
    "pascal": D("n: int 1..60.", lambda r: [r.randint(1, 60)], max_distinct=60),
    "possible_change": D("coins: 0-4 DISTINCT ints in 1-10 (any order); total: int -5..30.",
                         lambda r: [r.sample(range(1, 11), r.randint(0, 4)), r.randint(-5, 30)]),
    "powerset": D("arr: 0-6 DISTINCT one-letter strings from a-h (output order is checked, as in the tests).",
                  lambda r: [r.sample("abcdefgh", r.randint(0, 6))]),
    "quicksort": D("arr: 0-15 ints in -20..20.", lambda r: [[r.randint(-20, 20) for _ in range(r.randint(0, 15))]]),
    "reverse_linked_list": D(
        "Singly linked list of 0-15 Node objects with DISTINCT int values 0-99 (successor); argument: the "
        "head (None for the empty list). Output compared as the values along successor from the result.",
        lambda r: [r.sample(range(100), r.randint(0, 15))],
        lambda s, Node: [(_linked(list(s[0]), Node) or [None])[0]],
        canon=lambda out, args: _list_from(out, 17)),
    "rpn_eval": D(
        "tokens: a VALID postfix expression, tree depth <= 3, float leaves 1.0-9.0, operators + - * /. "
        "Inputs on which the reference divides by zero are dropped.",
        lambda r: [_rpn(r, 3)]),
    "shortest_path_length": D(
        "Directed graph of 1-7 Node objects (edge probability 0.25/0.4), NON-NEGATIVE int lengths 0-10 keyed "
        "by (node, node); startnode, goalnode random nodes. Output: length (inf if unreachable).",
        _spl_gen, _spl_build),
    "shortest_path_lengths": D(
        "n: int 1-6; length_by_edge: DAG edges (i, j) (order fixed by a random permutation, probability 0.4), "
        "int lengths -5..10, so NO negative cycles. Output compared on all n*n pairs.",
        _lengths_gen, lambda s, Node: [s["n"], {(u, v): w for u, v, w in s["edges"]}], canon=_lengths_canon),
    "shortest_paths": D(
        "weight_by_edge: DAG on 2-7 nodes named A-G (random order, edge probability 0.45), int weights "
        "-5..10, so NO negative cycles; source = the first node of the order, and every other node has at "
        "least one incoming edge (precondition of the reference). Output: dict node -> distance.",
        _paths_gen, lambda s, Node: [s["source"], {(u, v): w for u, v, w in s["edges"]}]),
    "shunting_yard": D("tokens: infix list ints 1-50 alternating with + - * / (0-5 operators, no parentheses), or [].",
                       lambda r: [_shunting(r)]),
    "sieve": D("max: int 0..1000.", lambda r: [r.randint(0, 1000)]),
    "sqrt": D("x: int 1-1000 or float 0.5-1000.0; epsilon in {0.5, 0.1, 0.01, 0.001}. Compared with "
              "pytest.approx(reference, abs=epsilon), as test_sqrt.", _sqrt_gen, compare="approx_eps"),
    "subsequences": D("a: int -2..10; b: int -2..12; k: int 0..4.",
                      lambda r: [r.randint(-2, 10), r.randint(-2, 12), r.randint(0, 4)]),
    "to_base": D("num: int 1..10**6; b: int 2..36.", lambda r: [r.randint(1, 10 ** 6), r.randint(2, 36)]),
    "topological_ordering": D(
        "nodes: list (random order) of 1-8 Node objects forming a DAG (incoming_nodes/outgoing_nodes "
        "consistent, edge probability 0.35). Several orders are valid: PROPERTY = every node exactly once "
        "and every edge u -> v has u before v.",
        _topo_gen, _topo_build, canon=_values, compare="topo"),
    "wrap": D("cols: int 2..20; text: 0-15 random lowercase words joined by single spaces, every word "
              "1-10 letters and STRICTLY shorter than cols (precondition: the reference loops forever otherwise).",
              _wrap_gen),
}
