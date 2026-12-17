"""Finite checks for the Anderson, Wernhard and reverse-premise comparisons.

The literal models have one individual at every world. An intension is therefore
a set of worlds. The frame comparison uses relations alone. Only --with-z3 needs
external packages. No input or evidence file is modified by this program.
"""
import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V = ROOT / "verification"
TARGETS = ("P1", "P1s", "P2", "P2s", "C", "Cs", "MC", "PG", "T1", "T2")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def subsets(elements):
    t = tuple(sorted(elements, key=lambda e: (len(e), sorted(e)) if isinstance(e, frozenset) else e))
    for mask in range(1 << len(t)):
        yield frozenset(x for i, x in enumerate(t) if mask & (1 << i))


@lru_cache(None)
def families(W, row, scott):
    """Test A1a (A1 for Scott) and A2 directly for every candidate family."""
    props = tuple(subsets(W))
    out = []
    for P in subsets(props):
        if any(W - f in P for f in P):
            continue
        if scott and any(f not in P and W - f not in P for f in props):
            continue
        if any(g not in P and (f & row) <= g for f in P for g in props):
            continue
        out.append(P)
    return out


def anderson_models(R):
    W = frozenset(range(len(R)))
    props = tuple(subsets(W))

    def essence(f, row):
        return all((row <= g) == ((f & row) <= g) for g in props)  # D2A

    NE = frozenset(w for w in W if all(
        R[w] <= f for f in props if essence(f, R[w])))  # D3
    with_b = without_b = 0
    for P in product(*(families(W, row, False) for row in R)):
        if not all(P[w] <= P[v] for w in W for v in R[w]):
            continue  # A4a
        G = frozenset(w for w in W if all(
            (f in P[w]) == (R[w] <= f) for f in props))  # D1A
        if all(G in P[w] and NE in P[w] for w in W):  # A3 and A5
            without_b += 1
            with_b += int(all(P[v] <= P[w] for w in W for v in R[w]))  # A4b
    return without_b, with_b


def anderson(with_z3):
    W = frozenset(range(3))
    rows = [tuple(t for t in subsets(W) if i in t) for i in range(3)]
    total = no_b = yes_b = 0
    lost = []
    if with_z3:
        sys.path.insert(0, str(ROOT / "experiments_v1_5"))
        from common import homl
    for R in product(*rows):
        if not all(R[v] <= R[w] for w in W for v in R[w]):
            continue
        total += 1
        a, b = anderson_models(R)
        no_b += int(a > 0)
        yes_b += int(b > 0)
        if a and not b:
            lost.append([sorted(row) for row in R])
        if with_z3:
            edges = frozenset((i, j) for i in W for j in R[i])
            for drop, count in [(("A4b",), a), ((), b)]:
                result = homl.frame_report(3, 1, edges, "A", "pos", "none",
                                           ("C",), full=True, drop=drop)
                check(not result["unknown"] and result["sat"] == bool(count), (R, drop))
    fork = anderson_models((W, frozenset({1}), frozenset({2})))
    check((total, no_b, yes_b) == (29, 29, 26) and fork == (2, 0), "S4 result")
    return dict(labelled=total, without_A4b=no_b, with_A4b=yes_b,
                excluded_successor_rows=lost, fork_models_without_A4b=fork[0],
                fork_models_with_A4b=fork[1])


def scott(n):
    """A1, A2, A4, D1 alone. Count assignments and test both equivalences."""
    W = frozenset(range(n))
    models = tests = separate = 0
    for R in product(subsets(W), repeat=n):
        for P in product(*(families(W, row, True) for row in R)):
            if not all(P[w] <= P[v] for w in W for v in R[w]):
                continue
            models += 1
            G = frozenset(w for w in W if all(w in f for f in P[w]))
            for w in W:
                check((G in P[w]) == bool(R[w] & G), "P(G) vs possible Q")
                check((W - G in P[w]) == R[w].isdisjoint(G), "P(not G) vs necessary not Q")
                separate += int(bool(R[w] - G) and W - G not in P[w])
                tests += 1
    check(tests > 0 and (n == 1 or separate > 0), "empty test or missing distinction")
    return dict(worlds=n, models=models, pointed_models=tests,
                possible_absence_without_positive_complement=separate, disagreements=0)


def wernhard(n):
    W = frozenset(range(n))
    good = worlds = valid = 0
    for R in product(subsets(W), repeat=n):
        sinks = {i for i in W if R[i] == {i}}
        T = [sinks & row for row in R]
        if any(len(s) != 1 for s in T):
            continue
        if any(T[i] != T[j] for i in W for j in R[i]):
            continue
        good += 1
        for x in W:
            # Wernhard, arXiv:2110.11108, section 4, Macro 37 with x fixed.
            cond = all(x == y or y == z or x in R[y] or z in R[y]
                       for y in R[x] for z in R[x])
            check(cond == (R[x] == T[x]), ("frame condition", R, x))
            worlds += 1
        valid += int(all(R[x] == T[x] for x in W))
    check(good == (1, 5, 61, 2313)[n - 1], "admissible frames")
    return dict(worlds=n, admissible=good, pointed_frames=worlds,
                globally_valid=valid, disagreements=0)


def read(path, variant, fields):
    with path.open(encoding="utf8", newline="") as f:
        data = list(csv.DictReader(f))
    if variant == "A0":
        check(all(r["variant"] == variant for r in data), "invalid comparison variant")
    items = [r for r in data if r["variant"] == variant]
    result = {tuple(r[k] for k in fields): r for r in items}
    check(len(result) == len(items), "duplicate key")
    return result


def compare_grids(original, supplement):
    fields = ("cls", "quant", "mirror")
    sizes = fields + ("nw", "ni")
    a = read(original / "cases.csv", "A", sizes)
    b = read(supplement / "cases.csv", "A0", sizes)
    cells = read(supplement / "cells.csv", "A0", fields)
    old_cells = read(original / "cells.csv", "A", fields)
    check(len(b) == 312 and a.keys() == b.keys(), "paired cases")
    check(len(cells) == 30 and cells.keys() == old_cells.keys(), "paired cells")
    groups = defaultdict(list)
    changes = []
    outcomes = Counter()
    for key, row in b.items():
        groups[key[:3]].append(row)
        total, new, old = int(row["frames"]), int(row["sat_frames"]), int(a[key]["sat_frames"])
        check(row["frames"] == a[key]["frames"] and 0 <= old <= new <= total, key)
        if old != new:
            check(key[0] not in ("KB", "S5"), "A4b on symmetric frames")
            changes.append(dict(zip(sizes, key), with_A4b=old, without_A4b=new))
        for target in TARGETS:
            val = row[target]
            check(val == a[key][target] and val in ("V", "x", "-"), (key, target))
            check((val == "-") == (new == 0), "inconsistent verdict")
            outcomes[val] += 1
    check(groups.keys() == cells.keys(), "cell coverage")
    for k, rows in groups.items():
        for t in TARGETS:
            values = {r[t] for r in rows}
            agg = "x" if "x" in values else "V" if "V" in values else "-"
            check(agg == cells[k][t] == old_cells[k][t], (k, t))
    total = sum(int(r["frames"]) for r in b.values())
    check(total == 26070 and len(changes) == 24, "comparison totals")
    return dict(cases=len(b), cells=len(cells), frame_queries=total,
                sat_with_A4b=sum(int(r["sat_frames"]) for r in a.values()),
                sat_without_A4b=sum(int(r["sat_frames"]) for r in b.values()),
                outcomes_without_A4b=dict(outcomes), target_differences=0,
                cases_with_changed_counts=changes)


def calculate(supplement, with_z3=False):
    return dict(anderson_s4=anderson(with_z3),
                scott=[scott(n) for n in range(1, 4)],
                wernhard=[wernhard(n) for n in range(1, 5)],
                comparison=compare_grids(V / "grid", supplement))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-z3", action="store_true", help="cross-check 58 S4 decisions")
    parser.add_argument("--supplement", type=Path, default=V / "anderson_a4a")
    args = parser.parse_args()
    print(json.dumps(calculate(args.supplement, args.with_z3), indent=2, sort_keys=True))
