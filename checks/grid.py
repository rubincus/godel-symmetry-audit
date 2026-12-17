"""Recompute the main grid or its Anderson comparison without A4b. Abort on unknown. Keep a full witness for each refutation."""
import argparse
import csv
import itertools
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments_v1_5"))
from common import homl
from experiments.E05_rejilla_simetria import CLAIMS

KEY = ["variant", "cls", "quant", "mirror"]
SIZES = [(1, 1), (1, 2), (1, 3), (1, 4), (2, 1), (2, 2), (2, 3),
         (3, 1), (3, 2), (4, 1)]


def jobs(a4a_only=False):
    for cls in homl.FRAME_CLASSES:
        sizes = SIZES + ([(5, 1)] if cls in ("KB", "S5") else [])
        for nw, ni in sizes:
            frames = homl.frames(nw, cls)
            for variant, q, mirror in itertools.product(("A0",) if a4a_only else "SAF", ("pos", "act"), ("none", "b", "c")):
                for start in range(0, len(frames), 24):
                    yield ((variant, cls, q, mirror, nw, ni), frames[start:start+24])


def compute(job):
    key, frames = job
    variant, _, q, mirror, nw, ni = key
    examples = {}
    count = 0
    for relation in frames:
        # Keep every frame's consistency query, even if all targets have been refuted.
        targets = [c for c in CLAIMS if c not in examples]
        if not targets:
            targets = ["P1"]
        # In the archived encoder, A includes A4b. A0 explicitly omits it.
        system = "A" if variant == "A0" else variant
        drop = ("A4b",) if variant == "A0" else ()
        rep = homl.frame_report(nw, ni, relation, system, q, mirror, targets, drop=drop)
        if rep["unknown"]:
            raise RuntimeError(f"Undecided query {key} {relation} {rep['unknown']}")
        count += rep["sat"]
        for c, (w, mdl) in rep["cm"].items():
            if variant == "A0":
                mdl["variant"] = "A0"
            examples.setdefault(c, dict(world=w, model=mdl))
    return key, len(frames), count, examples


def save(path, header, rows):
    with path.open("w", encoding="utf8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--a4a-only", action="store_true",
                        help="Repeat the Anderson grid with A4a alone (variant A0)")
    args = parser.parse_args()
    args.directory.mkdir(exist_ok=False, parents=True)
    all_cases = {}
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for i, (key, n, sat, ex) in enumerate(pool.map(compute, jobs(args.a4a_only))):
            a = all_cases.setdefault(key, [0, 0, {}])
            a[0] += n
            a[1] += sat
            for c, witness in ex.items():
                a[2].setdefault(c, witness)
            if i % 250 == 0:
                print(i, key, flush=True)
    cases, cells, witnesses = [], {}, {}
    for key, (n, sat, ex) in sorted(all_cases.items()):
        row = ["x" if c in ex else ("V" if sat else "-") for c in CLAIMS]
        cases.append(list(key) + [n, sat] + row)
        cells.setdefault(key[:4], []).append(row)
        if ex:
            witnesses["|".join(map(str, key))] = ex
    expected = (312, 30, 26070) if args.a4a_only else (936, 90, 78210)
    if (len(cases), len(cells), sum(r[6] for r in cases)) != expected:
        raise RuntimeError("Unexpected grid dimensions")
    summary = []
    for key, rows in cells.items():
        verdict = ["x" if "x" in col else ("V" if "V" in col else "-") for col in zip(*rows)]
        summary.append(list(key) + verdict)
    save(args.directory / "cases.csv", KEY + ["nw", "ni", "frames", "sat_frames"] + list(CLAIMS), cases)
    save(args.directory / "cells.csv", KEY + list(CLAIMS), summary)
    (args.directory / "witnesses.json").write_text(json.dumps(witnesses, separators=(",", ":"))+"\n", encoding="utf8")
    print(len(cases), "cases,", len(cells), "cells,", sum(r[6] for r in cases), "frame queries")


if __name__ == "__main__":
    main()
