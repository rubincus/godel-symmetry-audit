"""Verify archival checksums and recompute the main totals from row-level records."""
import ast
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import replay
import comparisons
import global_validity
import rigid
import frame_criteria

ROOT = Path(__file__).resolve().parents[1]
B1 = ROOT / "runs/RUN_20261217_101109_full"
B2 = ROOT / "runs/RUN_20261217_122325_full"
V = ROOT / "verification"


def expect(condition, label):
    if not condition:
        raise ValueError(label)


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def manifest(folder):
    files = set()
    for line in (folder/"MANIFEST.sha256").read_text(encoding="utf8").splitlines():
        digest, name = line.split("  ", 1)
        path = (folder/name).resolve()
        expect(folder.resolve() in path.parents and name not in files, name)
        expect(hashlib.sha256(path.read_bytes()).hexdigest() == digest, name)
        files.add(name)
    expect(files == {p.relative_to(folder).as_posix() for p in folder.rglob("*")
                     if p.is_file() and p.name != "MANIFEST.sha256"}, folder)
    return len(files)


def archive():
    expect((manifest(B1), manifest(B2)) == (25, 10), "archival file count")
    selected = []
    for base, experiment in ((B1, "E06"), (B1, "E09"), (B1, "E11"), (B2, "E10")):
        selected.extend(read_json(next(base.glob(experiment+"*/metrics.json")))["checks"])
    expect(len(selected) == 20 and all(c["cumple"] for c in selected), "selected checks")
    early = read_json(next(B1.glob("E10*/metrics.json")))
    failed = [c for c in early["checks"] if not c["cumple"]]
    expect(len(failed) == 1 and failed[0]["valor"] == 3322 and failed[0]["tolerancia"] == 5000,
           "B1 superseded coverage check")
    for base, n in [(B1, 3322), (B2, 21025)]:
        records = read_csv(next(base.glob("E10*/*vs_smt.csv")))
        totals = read_json(next(base.glob("E10*/E10_resumen.json")))
        expect(len(records) == totals["casos"] and sum(int(r["comparaciones"]) for r in records) ==
               totals["comparaciones"] == n, "E10 coverage")
        expect(sum(int(r["desacuerdos"]) for r in records) == totals["desacuerdos"] == 0 and
               totals["local_vs_completo_comparaciones"] == 15680 and
               totals["local_vs_completo_desacuerdos"] == 0 and
               totals["mutacion_local_sin_A2_desacuerdos"] == 1, "E10")
    rows = read_csv(next(B1.glob("E06*/E06_postulados.csv")))
    expect(len(rows) == 136, "E06")
    for r in rows:
        ab = ast.literal_eval(r["ablaciones"])
        expect(set(ab.values()) <= {"valid", "countermodel"}, "ablation status")
        need = {a for a in ab if ab[a] == "countermodel"}
        expect(need == set(filter(None, r["necesarios"].split("|"))), "E06 reported dependencies")
        if r["variant"] == "A" and r["claim"] == "C":
            expect(need == {"A1", "A2", "A3"}, "Anderson C")
        if r["variant"] == "S" and r["claim"] == "P1":
            expect(need == {"A5"}, "Scott P1")
    census = read_csv(next(B1.glob("E09*/E09_censo.csv")))
    counts = {(r["cls"], r["nw"]): int(r["admiten_S"]) for r in census}
    expect(len(counts) == 15 and counts["K", "5"] == 340601 and
           sum(int(r["marcos"]) for r in census if r["cls"] == "K") == 33620480, "census")
    rec = read_csv(next(B1.glob("E09*/*recurrencia.csv")))
    expect(len(rec) == 15 and all(counts[r["cls"], r["nw"]] == int(r["admiten_recurrencia"])
                                   == int(r["admiten_censo"]) for r in rec), "recurrence")
    z = read_csv(next(B1.glob("E09*/*vs_z3.csv")))
    expect(sum(int(r["marcos"]) for r in z) == 21536 and
           sum(int(r["desacuerdos"]) for r in z) == 0, "frame-size checks")
    rows = read_csv(next(B1.glob("E11*/E11_anderson*.csv")))
    by_theory = Counter(r["teoria"] for r in rows)
    expect(len(by_theory) == 4 and set(by_theory.values()) == {70} and
           all((r["con_modelo"] == "True") == (r["teoria"] == "A1a,A2,A2*") for r in rows), "E11")
    print("B1/B2: 35 hashes verified. 20 selected checks passed. Expected superseded B1 failure confirmed.")


def grid():
    folder = V/"grid"
    rows = read_csv(folder/"cases.csv")
    cells = read_csv(folder/"cells.csv")
    groups = defaultdict(list)
    fields = ["P1","P1s","P2","P2s","C","Cs","MC","PG","T1","T2"]
    key = lambda r: tuple(r[k] for k in ("variant","cls","quant","mirror"))
    outcomes = Counter(r[c] for r in rows for c in fields)
    expect(len(rows) == 936 and len(cells) == 90 and sum(int(r["frames"]) for r in rows) == 78210,
           "grid size")
    expect(outcomes == {"-":3910, "V":3448, "x":2002}, "grid outcomes")
    for r in rows:
        groups[key(r)].append(r)
    expect(len(groups) == 90 and set(map(key, cells)) == set(groups), "cell keys")
    for r in cells:
        for c in fields:
            values = {a[c] for a in groups[key(r)]}
            expect(r[c] == ("x" if "x" in values else "V" if "V" in values else "-"), (key(r), c))
    print("Grid: 936 cases, 90 cells, 78,210 frame queries. Every aggregate matches.")
    replay.main(folder)


if __name__ == "__main__":
    archive()
    grid()
    info = read_json(V/"four_worlds.json")
    expect((info["z3_calls"],info["admitting_labelled"],info["disagreements"],info["unknown"])
           == (6088,2313,0,0), "four-world result")
    print("Additional verification files checked:", manifest(V))
    expected = read_json(V / "comparisons.json")
    actual = comparisons.calculate(V / "anderson_a4a")
    expect(actual == expected, "finite comparisons")
    print("Anderson: 312 paired cases. Frame counts differ in 24 cases. All 3,120 verdicts agree.")
    print("S4: 29 vs 26 labelled frames. Scott: 673 pointed models. Wernhard: 9,446 pointed frames.")
    replay.main(V / "anderson_a4a")
    global_validity.verify()
    frame_criteria.verify()
    rigid.rigid(V / "grid/cases.csv")

    # Compare regenerated rows with the supplied evidence. Ignore machine times and
    # solver-dependent witness summaries. Compare the full ablation verdicts.
    for exp, base in (("E06", B1), ("E09", B1), ("E10", B2), ("E11", B1)):
        mode = "pilot" if exp == "E06" else "full"
        candidates = list((V/mode).glob(exp+"*/*.csv"))
        expect(bool(candidates), exp)
        for path in candidates:
            ref = read_csv(next(base.glob(exp+"*/"+path.name)))
            if exp == "E06":
                ref = [r for r in ref if r["nw"] == r["ni"] == "2"]
            def values(items):
                return [{k:v for k,v in r.items() if k not in ("segundos","segundos_nw","testigos")} for r in items]
            expect(values(read_csv(path)) == values(ref), path.name)
    reports = [read_json(p) for p in V.glob("*/*/metrics.json")]
    expect(len(reports) == 11 and sum(len(r["checks"]) for r in reports) == 65 and
           all(r["estado"] == "CIERRA" and all(c["cumple"] for c in r["checks"]) for r in reports), "reruns")
    print("Reruns: 5 full and 6 pilot modules, 65 checks. All overlapping CSV verdicts match.")
