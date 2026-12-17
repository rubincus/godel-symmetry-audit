"""Check Scott's system on every four-world isomorphism class, for |D|=1 and 2."""
import argparse
import itertools
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments_v1_5"))
from common import homl
from experiments.E02_espejo_clausura_inconsistente import _familias_rapido

W = range(4)


def representatives():
    unseen = set(range(65536))
    for mask in range(65536):
        if mask not in unseen:
            continue
        edges = frozenset((i, j) for i in W for j in W if mask & (1 << (4*i + j)))
        orbit = {sum(1 << (4*p[i] + p[j]) for i, j in edges)
                 for p in itertools.permutations(W)}
        if not orbit <= unseen:
            raise RuntimeError("Overlapping orbits")
        unseen -= orbit
        yield mask, edges, len(orbit)
    if unseen:
        raise RuntimeError("Incomplete coverage")


def criterion(edges):
    reach = [{j for i, j in edges if i == w} for w in W]
    sinks = {w for w in W if reach[w] == {w}}
    choices = [row & sinks for row in reach]
    return (all(len(c) == 1 for c in choices) and
            all(choices[i] == choices[j] for i, j in edges))


def check(item):
    mask, edges, weight = item
    expected = criterion(edges)
    for size in (1, 2):
        status = homl.satisfiable(4, size, edges, "S", "pos", "none")[0]
        if status != ("sat" if expected else "unsat"):
            raise RuntimeError(f"mask={mask}, individuals={size}, expected={expected}, Z3={status}")
    return weight, expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(check, representatives(), chunksize=8))
    summary = dict(worlds=4, individuals=[1, 2], representatives=len(results),
                   admitting_representatives=sum(x for _, x in results),
                   labelled=sum(k for k, _ in results),
                   admitting_labelled=sum(k for k, x in results if x),
                   z3_calls=2*len(results), disagreements=0, unknown=0,
                   maximal_intersecting=[_familias_rapido(m)[0] for m in range(1, 7)])
    if (summary["representatives"], summary["labelled"], summary["admitting_labelled"]) != (3044, 65536, 2313):
        raise RuntimeError(summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
