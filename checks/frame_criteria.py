"""Check the frame theorems with integer bit sets and no solver.

R[w] has bit v set for each wRv. In A, start with T(w)=R(w) and
delete impossible elements until the inclusions and support condition
are satisfied or a row becomes empty. The strong system A+ has an
independent test using the intersection of the rows of a component.
"""
import argparse
import ast
import csv
import json
from collections import Counter
from functools import lru_cache
from itertools import product
from math import comb
from pathlib import Path

import rigid

ROOT = Path(__file__).resolve().parents[1]
V = ROOT / "verification"
SAVED = V / "frame_criteria.json"


def check(ok, info):
    if not ok:
        raise ValueError(info)


@lru_cache(None)
def bits(mask):
    return tuple(i for i in range(mask.bit_length()) if mask >> i & 1)


def support(R):
    """Greatest family contained in R satisfying both implications."""
    T = list(R)
    while all(T):
        before = T.copy()
        forbidden = sum(1 << s for s in range(len(R)) if R[s] != T[s])
        for w, row in enumerate(R):
            T[w] &= ~forbidden
            for v in bits(row):
                T[v] &= T[w]
        if T == before:
            return True
    return False


def component_test(R):
    """Return the list of final clusters for A+, or None on failure."""
    pending = (1 << len(R)) - 1
    answer = []
    while pending:
        C = pending & -pending
        previous = 0
        while C != previous:
            previous = C
            for w, row in enumerate(R):
                if C & ((1 << w) | row):
                    C |= (1 << w) | row
        T = C
        for w in bits(C):
            T &= R[w]
        if not T or any(R[s] != T for s in bits(T)):
            return None
        answer.append(T)
        pending &= ~C
    return answer


def diagnose(R):
    clusters = component_test(R)
    strong = clusters is not None
    scott = strong and all(t.bit_count() == 1 for t in clusters)
    weak = support(R)
    check(not strong or weak, R)
    return scott, strong, weak


def recurrence(n, cls):
    preorders = (1, 1, 4, 29, 355)
    a = [1]
    for j in range(1, n + 1):
        value = 0
        for m in range(1, j + 1):
            b = 0
            for k in range(1, m + 1):
                r = m - k
                choices = {"K": 2 ** (r*r), "KT": 2 ** (r*(r-1)),
                           "S4": preorders[r], "KB": int(r == 0), "S5": int(r == 0)}
                b += comb(m, k) * choices[cls]
            value += comb(j-1, m-1) * b * a[j-m]
        a.append(value)
    return a[1:]


def labelled():
    # Check existence also by direct search over all nonempty T(w).
    rows, pointed = [], 0
    for n in range(1, 5):
        totals = [0, 0, 0]
        options = [[s for s in range(1, 1 << n) if s & ~r == 0] for r in range(1 << n)]
        for R in product(range(1 << n), repeat=n):
            result = diagnose(R)
            totals = [a+b for a, b in zip(totals, result)]
            if n <= 3:
                weak = strong = False
                for T in product(*(options[row] for row in R)):
                    if any(T[s] != R[s] for row in T for s in bits(row)):
                        continue
                    if any(T[v] & ~T[w] for w in range(n) for v in bits(R[w])):
                        continue
                    weak = True
                    if all(T[v] == T[w] for w in range(n) for v in bits(R[w])):
                        strong = True
                        break
                check((strong, weak) == result[1:], ("supports", R))
            if all(R) and all(R[w] & ~R[v] == 0 for w in range(n) for v in bits(R[w])):
                for Q in range(1 << n):
                    if any(R[w] & ~Q for w in bits(Q)):
                        continue
                    for row in R:
                        check(bool(row & ~Q) == (row & Q == 0), ("Euclidean", R, Q))
                        pointed += 1
        rows.append(dict(worlds=n, frames=2**(n*n), S=totals[0], Aplus=totals[1], A=totals[2]))
    check(pointed == 4902, pointed)
    return rows, pointed


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def archived_grids():
    # Enumerate representatives independently of the SMT encoder.
    counts = Counter()
    for n in range(1, 6):
        for edges, classes in rigid.rels(n):
            R = tuple(sum(1 << v for v in row) for row in edges)
            for cls in classes:
                counts[n, cls, 'all'] += 1
            for name, yes in zip(('S', 'A', 'A0'), diagnose(R)):
                for cls in classes:
                    counts[n, cls, name] += int(yes)
    tested = Counter()
    for folder in ('grid', 'anderson_a4a'):
        for r in read(V / folder / 'cases.csv'):
            name, mirror = r['variant'], r['mirror']
            if name == 'F' or not (mirror == 'none' or (name == 'S' and mirror == 'b')):
                continue
            n, cls = int(r['nw']), r['cls']
            expected = counts[n, cls, name]
            # Actualist grid satisfiability allows the existence sets to vary.
            if mirror == 'b' and int(r['ni']) < 3:
                expected = 0
            check(counts[n, cls, 'all'] == int(r['frames']), r)
            check(expected == int(r['sat_frames']), r)
            tested[name + '_' + mirror + '_' + r['quant']] += 1
    check(len(tested) == 8 and set(tested.values()) == {52}, tested)
    return dict(tested)


def deletions():
    """Reconstruct Table 5 from the archived outcomes, without rerunning Z3."""
    f = ROOT / 'runs/RUN_20261217_101109_full/E06_postulados_consumidos/E06_postulados.csv'
    seen = set()
    for r in read(f):
        a, c, p = r['variant'], r['cls'], r['claim']
        n, d, regime = int(r['nw']), int(r['ni']), r['quant']
        act = regime == 'act'
        if (a, p) in [('S', 'PG'), ('F', 'MC')]:
            continue
        expected = {
            ('S', 'P1'): ['A5'], ('S', 'MC'): ['A1', 'A2', 'A5'],
            ('S', 'C'): ['A1', 'A2', 'A5'] + ['A3']*(d == 3),
            ('S', 'T1'): ['A1', 'A2'], ('S', 'T2'): ['A1'],
            ('A', 'C'): ['A1', 'A2', 'A3'],
            ('A', 'P1'): ['A2']*act + ['A3']*(c == 'K' or n == 3),
            ('F', 'P1'): ['A1'] + ['A4', 'A5']*act,
            ('F', 'C'): ['A1'] + ['A2', 'A4', 'A5']*act + ['A3']*(d == 3)
        }[a, p]
        key = (a, c, p, n, d, regime)
        check(key not in seen and r['valido'] == 'valid', r)
        seen.add(key)
        drops = ast.literal_eval(r['ablaciones'])
        check(set(drops) == set(['A1','A2','A3','A4','A5'] + ['A4b']*(a == 'A')), r)
        check(all(v == ('countermodel' if k in expected else 'valid')
                  for k, v in drops.items()), r)
    check(len(seen) == 120, len(seen))
    return len(seen)


def subsets(universe):
    mask = universe
    while mask:
        yield mask
        mask = (mask - 1) & universe


@lru_cache(None)
def positives(U, size, scott):
    """All nonempty upward families on existing pairs, lifted to intensions."""
    # For independent finite checks at most four existing pairs. Bits in P index full intensions.
    # Generate the antichain of minimal positive subsets, always pairwise meeting.
    out = []
    masks = range(1 << size)
    whole = (1 << (1 << size)) - 1

    def extend(chosen, remaining):
        if chosen:
            P = sum(1 << X for X in masks if any(X & Y == Y for Y in chosen))
            if not scott or P.bit_count() * 2 == whole.bit_count():
                out.append(P)
        for i, Y in enumerate(remaining):
            larger = [Z for Z in remaining[i+1:] if (Y & Z) not in (0, Y, Z)]
            extend(chosen + [Y], larger)

    extend([], list(subsets(U)))
    return out


@lru_cache(None)
def literal_ne(row, w, U, d, n, scott):
    """Evaluate D2 or D2A and D3 by universal quantification over properties."""
    masks = range(1 << (n*d))
    result = 0
    successors = [(U & (((1 << d)-1) << (v*d))) for v in bits(row)]
    for x in range(d):
        point = 1 << (w*d+x)
        column = sum(1 << (v*d+x) for v in bits(row))
        for X in masks:
            if scott:
                essence = X & point and all(not Y & point or not (U & X & ~Y) for Y in masks)
            else:
                essence = all(bool(column & ~Y) == bool(U & X & ~Y) for Y in masks)
            if essence and any(not X & domain for domain in successors):
                break
        else:
            result |= point
    return result


def families(R, U, E, d, scott):
    """Directly evaluate D1 or D1A, A3, its mirror, A4(a,b) and A5."""
    n = len(R)
    space = range(1 << (n*d))
    NE = sum(literal_ne(row, w, U[w], d, n, scott) for w, row in enumerate(R))
    choices = []
    for w, row in enumerate(R):
        choices.append([])
        for P in positives(U[w], n*d, scott):
            if not P >> NE & 1:
                continue
            G = 0
            for x in range(d):
                point = 1 << (w*d+x)
                column = sum(1 << (v*d+x) for v in bits(row))
                if scott:
                    godlike = all(X & point for X in bits(P))
                else:
                    godlike = all(bool(P >> X & 1) == (X & column == column) for X in space)
                if godlike:
                    G |= point
            choices[w].append((P, G))
    direct = mirror = strong = False
    for model in product(*choices):
        P, g = zip(*model)
        if any(P[w] & ~P[v] for w in range(n) for v in bits(R[w])):
            continue
        G = sum(g)
        if scott and all(p >> (space.stop-1-G) & 1 for p in P):
            mirror = True
            check(not G, 'D1 and mirror')
        if all(p >> G & 1 for p in P):
            direct = True
            constant = all(P[w] == P[v] for w in range(n) for v in bits(R[w]))
            strong |= constant
            if scott:
                expected = sum(1 << i for i, row in enumerate(R) if row == 1 << i)
                observed = sum(1 << i for i in range(n) if G & (E[i] << (d*i)))
                check(observed == expected, ("Scott Q", R, E, model))
    return (direct, mirror) if scott else (direct, strong)


def fixed_domains():
    """Prescribe the existence sets instead of letting the search choose them."""
    tests = varying = 0
    for n, d in [(1,1), (1,2), (1,3), (1,4), (2,1), (2,2), (2,3), (3,1)]:
        for R in product(range(1 << n), repeat=n):
            clusters = component_test(R)
            scott = bool(clusters) and all(t.bit_count() == 1 for t in clusters)
            for E in product(range(1, 1 << d), repeat=n):
                if sum(e.bit_count() for e in E) > 4:
                    continue
                U = [sum(E[v] << (v*d) for v in bits(row)) for row in R]
                mirror = scott and all(E[bits(t)[0]].bit_count() >= 3 for t in clusters)
                strong = bool(clusters) and all(any(all(E[s] >> y & 1 for s in bits(t))
                                                     for y in range(d)) for t in clusters)
                columns = [sum(1 << (v*d+x) for v in bits(R[s]))
                           for s in range(n) for x in range(d)]
                weak = any(all(B[v] & ~B[w] == 0 for w in range(n) for v in bits(R[w]))
                           and all(B[i//d] == columns[i] for row in B for i in bits(row))
                           for B in product(*(subsets(row) for row in U)))
                check(families(R, U, E, d, True) == (scott, mirror), ("Scott", R, E))
                check(families(R, U, E, d, False) == (weak, strong), ("Anderson", R, E))
                tests += 1
                varying += int(len(set(E)) > 1)
    return dict(total=tests, nonconstant=varying)



def partitions(n):
    """Blocks are bit masks. Introduce worlds in increasing label order."""
    if n == 0:
        yield ()
    else:
        marker = 1 << (n-1)
        for p in partitions(n-1):
            yield p + (marker,)
            for j, block in enumerate(p):
                yield p[:j] + (block | marker,) + p[j+1:]


def cluster_census(n):
    # Enumerate the relations themselves without using the counting recurrence.
    counts = Counter()
    for parts in partitions(n):
        for clusters in product(*(subsets(block) for block in parts)):
            choices = [None] * n
            for block, T in zip(parts, clusters):
                other = block ^ T
                for w in bits(T):
                    choices[w] = [T]
                for w in bits(other):
                    choices[w] = [T] + [T | extra for extra in subsets(other)]
            for R in product(*choices):
                counts["K"] += 1
                reflexive = all(row >> w & 1 for w, row in enumerate(R))
                symmetric = all(R[v] >> w & 1 for w, row in enumerate(R) for v in bits(row))
                if reflexive:
                    counts["KT"] += 1
                    transitive = all(not R[v] & ~row for row in R for v in bits(row))
                    if transitive:
                        counts["S4"] += 1
                        if symmetric:
                            counts["S5"] += 1
                if symmetric:
                    counts["KB"] += 1
    return dict(counts)


def self_dual(n):
    """Branch on one undecided subset and propagate monotonicity and duality."""
    universe = (1 << n) - 1
    domain = range(1 << n)
    supersets = [sum(1 << j for j in domain if i & j == i) for i in domain]
    downsets = [sum(1 << j for j in domain if i & j == j) for i in domain]

    def search(yes, no):
        if yes & no:
            return 0
        todo = ((1 << (1 << n)) - 1) & ~(yes | no)
        if not todo:
            return 1
        x = (todo & -todo).bit_length()-1
        y = universe ^ x
        return (search(yes | supersets[x], no | downsets[y]) +
                search(yes | supersets[y], no | downsets[x]))

    return search(0, 0)



def calculate():
    check([len(positives((1 << k) - 1, k, True)) for k in range(1, 5)] == [1, 2, 4, 12], 'self-dual families')
    rows, pointed = labelled()
    recurrence_counts = {name: recurrence(5, name) for name in ['K', 'KT', 'S4', 'KB', 'S5']}
    check(recurrence_counts['K'][:4] == [r['Aplus'] for r in rows], rows)
    for i in range(1, 6):
        check(cluster_census(i) == {k: series[i-1] for k, series in recurrence_counts.items()},
              ("A+ census", i))
    sd = [self_dual(n) for n in range(1, 7)]
    check(sd == [1, 2, 4, 12, 81, 2646], sd)
    return dict(labelled=rows, self_dual_counts=sd, fixed_domains=fixed_domains(), Aplus_recurrence=recurrence_counts,
                matched_cases=archived_grids(), euclidean_pointed=pointed,
                table5_source_rows=deletions())


def verify():
    data = calculate()
    check(data == json.loads(SAVED.read_text(encoding="utf8")), "frame_criteria.json")
    print("Frame criteria: 416 grid cases, 66,066 labelled relations, 4,902 Euclidean tests.")
    print("A+ recurrence matches direct generation. Fixed domains: 1,396 tests per system.")
    print("Table 5: matched the recorded deletions in all 120 contributing source rows.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="write a new JSON file")
    args = parser.parse_args()
    if args.output:
        data = calculate()
        with args.output.open('x', encoding='utf8', newline='\n') as f:
            json.dump(data, f, indent=2, sort_keys=True)
            f.write('\n')
    else:
        verify()
