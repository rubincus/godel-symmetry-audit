"""Recompute all rigid-extension grid verdicts using the Python standard library.

No calls to Z3, the search encoder or the countermodel evaluator. In particular,
T2 is calculated directly using the rigid extension of G at the initial world.
"""
import csv
from collections import Counter
from functools import lru_cache
from itertools import permutations, product, combinations
from pathlib import Path


def check(flag, data):
    if not flag:
        raise ValueError(data)


def rels(n):
    """Use orbit representatives. Only symmetric classes include five worlds."""
    W = range(n)
    perms = list(permutations(W))
    pairs = [(i, j) for i in W for j in W if n < 5 or i <= j]
    table = {(i, j): 1 << k for k, (i, j) in enumerate(pairs)}
    if n == 5:
        table.update({(j, i): table[i, j] for i, j in pairs})
    seen = set()
    for mask in range(1 << len(pairs)):
        if mask in seen:
            continue
        edges = [edge for edge in pairs if table[edge] & mask]
        for p in perms:
            seen.add(sum(table[p[i], p[j]] for i, j in edges))
        R = tuple(frozenset(j for j in W if mask & table[i, j]) for i in W)
        reflexive = all(i in R[i] for i in W)
        symmetric = all(i in R[j] for i in W for j in R[i])
        transitive = all(R[j] <= R[i] for i in W for j in R[i])
        yield R, [k for k, ok in [('K', n < 5), ('KT', n < 5 and reflexive),
                    ('S4', n < 5 and reflexive and transitive), ('KB', symmetric),
                    ('S5', symmetric and transitive and reflexive)] if ok]


@lru_cache(None)
def at_world(d, visible):
    """Rigid properties are subsets of D. A1 selects one member of each pair."""
    D = frozenset(range(d))
    properties = tuple(frozenset(c) for k in range(d+1) for c in combinations(D, k))
    pairs = [(X, D-X) for X in properties if 0 in X]
    entails = {X: [Y for Y in properties if all(X & Ev <= Y for Ev in visible)]
               for X in properties}
    # D2 and D3 from the definitions without a reduction of essence.
    ess = {(x, X) for x in D for X in properties if x in X and
           all(Y in entails[X] for Y in properties if x in Y)}
    inst = {X for X in properties if all(X & Ev for Ev in visible)}
    NE = frozenset(x for x in D if all(X in inst for y, X in ess if x == y))
    options = []
    for choice in product(*pairs):
        P = frozenset(choice)
        if not all(Y in P for X in P for Y in entails[X]):  # A2
            continue
        G = frozenset(x for x in D if all(x in X for X in P))  # D1
        mirror = {(True, True): 'none', (False, True): 'b', (True, False): 'c'}.get(
            (G in P, NE in P))
        if mirror is None:
            continue
        T1 = all(any(X & Ev for Ev in visible) for X in P)
        options.append((P, mirror, G, T1, ess))
    return options


def solve_frame(R, d, actual):
    n = len(R)
    W = range(n)
    domains = [frozenset(c) for k in range(1 if actual else d, d+1)
               for c in combinations(range(d), k)]
    result = {}
    for E in product(domains, repeat=n):
        opt = [at_world(d, frozenset(E[v] for v in R[w])) for w in W]
        for model in product(*opt):
            mirror = model[0][1]
            if not all(row[1] == mirror for row in model):
                continue
            if not all(model[w][0] <= model[v][0] for w in W for v in R[w]):  # A4
                continue
            bad = result.setdefault(mirror, set())
            Q = [bool(E[w] & model[w][2]) for w in W]
            for w, (P, _, G, T1, ess) in enumerate(model):
                C = all(Q[v] for v in R[w])
                Cs = all(not Q[v] for v in R[w])
                values = dict(P1=not Q[w] or C, P1s=Q[w] or Cs, P2=not Cs, P2s=not C,
                              C=C, Cs=Cs, MC=R[w] <= {w}, PG=G in P, T1=T1,
                              T2=all((x, G) in ess for x in G & E[w]))
                bad.update(k for k, v in values.items() if not v)
    return result


def rigid(path):
    with path.open(encoding='utf8', newline='') as f:
        rows = [r for r in csv.DictReader(f) if r['variant'] == 'F']
    counts, bad = Counter(), {}
    for n in range(1, 6):
        for R, classes in rels(n):
            for d in range(1, (4, 3, 2, 1, 1)[n-1]+1):
                for regime in ['pos', 'act']:
                    results = solve_frame(R, d, regime == 'act')
                    for cls, mir in product(classes, ['none', 'b', 'c']):
                        k = (n, d, cls, mir, regime)
                        counts[k, 'all'] += 1
                        if mir in results:
                            counts[k, 'sat'] += 1
                            bad.setdefault(k, set()).update(results[mir])
    unique = set()
    for row in rows:
        k = (int(row['nw']), int(row['ni']), row['cls'], row['mirror'], row['quant'])
        check(k not in unique, k)
        unique.add(k)
        check(counts[k, 'all'] == int(row['frames']), ('frames', k))
        check(counts[k, 'sat'] == int(row['sat_frames']), ('sat', k))
        for claim in ['P1','P1s','P2','P2s','C','Cs','MC','PG','T1','T2']:
            val = '-' if k not in bad else ('x' if claim in bad[k] else 'V')
            check(val == row[claim], (k, claim, val, row[claim]))
    check(len(unique) == 312 and unique == {k for k,t in counts if t == 'all'}, 'grid')
    frames = sum(counts[k, "all"] for k in unique)
    check(frames == 26070, "rigid frame instances")
    print(f"Rigid F: {len(unique)} cases, {frames:,} frame instances and 3,120 verdicts match.")


if __name__ == "__main__":
    rigid(Path(__file__).resolve().parents[1] / "verification/grid/cases.csv")
