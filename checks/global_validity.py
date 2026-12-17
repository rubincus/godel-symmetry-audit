"""Independent checks of global validity and the reverse premise (standard library).

Generate each Scott-admissible labelled relation from its unique sink map.
Check C world by world, then take a separate conjunction over the whole frame.
Compare the resulting list with the graphs of all idempotent self-maps and
with the closed count. The E09 archive records a world share, not the list.
"""
import argparse
import csv
import io
import json
from collections import Counter
from itertools import combinations, combinations_with_replacement, product
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "runs" / "RUN_20261217_101109_full" / "E09_censo_marcos_gpu"
SAVED = ROOT / "verification" / "global_validity"


def require(test, message):
    if not test:
        raise ValueError(message)


def powerset(values):
    for size in range(len(values) + 1):
        yield from combinations(values, size)


def admissible(n):
    """Choose the sinks, then assign each other world to one of them."""
    W = range(n)
    for k in range(1, n + 1):
        for sinks in combinations(W, k):
            others = [x for x in W if x not in sinks]
            for destinations in product(sinks, repeat=len(others)):
                t = dict(zip(others, destinations))
                # Within one fibre, all arrows among the non-sinks are free.
                options = []
                for x in others:
                    peers = [y for y in others if t[x] == t[y]]
                    options.append([(t[x],) + extra for extra in powerset(peers)])
                for rows in product(*options):
                    R = [(x,) for x in W]
                    for x, row in zip(others, rows):
                        R[x] = row
                    yield sinks, R


def count(n):
    W = range(n)
    by_sinks, valid, maps = Counter(), Counter(), set()
    pointed_Q = pointed_C = 0
    for sinks, R in admissible(n):
        k = len(sinks)
        by_sinks[k] += 1
        pointed_Q += k
        everywhere = True
        for x, row in enumerate(R):
            # Q holds at the sinks (Corollary 4.10). C at x tests all successors.
            C = all(v in sinks for v in row)
            condition = all(y == x or y == z or x in R[y] or z in R[y]
                            for y in row for z in row)
            require(C == condition == (len(row) == 1), (x, row, R))
            pointed_C += int(C)
            everywhere &= C
        if everywhere:
            f = tuple(row[0] for row in R)
            require(f not in maps, ("duplicate", f))
            maps.add(f)
            valid[k] += 1

    # Independently enumerate n^n functions, with no reference to accessibility.
    direct = {f for f in product(W, repeat=n) if all(f[f[x]] == f[x] for x in W)}
    require(maps == direct, ("idempotent graphs", n))
    breakdown = []
    for k in range(1, n + 1):
        term = comb(n, k) * k ** (n - k)
        require(valid[k] == term, ("closed formula", n, k))
        breakdown.append(dict(sinks=k, admissible=by_sinks[k], global_C=valid[k]))
    total = sum(by_sinks.values())
    return dict(worlds=n, admissible=total, frame_world_pairs=n * total,
                pairs_with_Q=pointed_Q, pairs_with_C=pointed_C,
                global_C=len(maps), by_sinks=breakdown), sorted(maps)


def reverse(n):
    """Every symmetric serial relation and every persistent truth set for Q."""
    W = range(n)
    pairs = list(combinations_with_replacement(W, 2))
    indexed = list(powerset(W))
    serial_symmetric = assignments = pointed = 0
    for edges in powerset(pairs):
        R = [set() for _ in W]
        for i, j in edges:
            R[i].add(j)
            R[j].add(i)
        if not all(R):
            continue
        serial_symmetric += 1
        for truth in indexed:
            Q = set(truth)
            if not all(R[x] <= Q for x in Q):
                continue
            assignments += 1
            for row in R:
                possible_not_Q = bool(row - Q)
                necessary_not_Q = row.isdisjoint(Q)
                require(possible_not_Q == necessary_not_Q, ("reverse", R, Q))
                pointed += 1
    return dict(worlds=n, serial_symmetric=serial_symmetric,
                persistent_assignments=assignments, pointed_assignments=pointed)


def artifacts():
    with (ARCHIVE / "E09_censo.csv").open(encoding="utf-8-sig", newline="") as f:
        E09 = {int(row["nw"]): row for row in csv.DictReader(f) if row["cls"] == "K"}
    summary = []
    for n in range(1, 6):
        row, maps = count(n)
        if n >= 3:
            require(int(E09[n]["admiten_S"]) == row["admissible"], ("E09 frames", n))
            require(round(float(E09[n]["C"]) * row["frame_world_pairs"]) == row["pairs_with_C"],
                    ("E09 C share", n))
        summary.append(row)
    require([r["global_C"] for r in summary] == [1, 3, 10, 41, 196], "global totals")
    report = dict(scott=summary, reverse=[reverse(n) for n in range(1, 5)])
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(["frame_id", "sinks", "f0", "f1", "f2", "f3", "f4"])
    for number, f in enumerate(maps, 1):
        writer.writerow([number, len(set(f)), *f])
    return {"counts.json": json.dumps(report, indent=2) + "\n",
            "five_worlds.csv": table.getvalue()}


def verify():
    for name, content in artifacts().items():
        require((SAVED / name).read_bytes() == content.encode("utf8"), name)
    print("Scott: 196 of 340,601 admissible five-world frames validate C globally.")
    print("All 1,703,005 pointed five-world tests and the serial symmetric checks passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="write results to a new directory")
    args = parser.parse_args()
    if args.output:
        files = artifacts()
        args.output.mkdir(parents=True, exist_ok=False)
        for name, content in files.items():
            (args.output / name).write_bytes(content.encode("utf8"))
    else:
        verify()
