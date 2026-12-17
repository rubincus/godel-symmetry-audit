"""Validate bounded-grid countermodels from the definitions. Python standard library only."""
import csv
import json
import sys
from functools import lru_cache
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


@lru_cache(maxsize=2048)
def evaluate(key, serialized):
    system, cls, regime, mirror, nw, ni = key.split("|")
    m = json.loads(serialized)
    require((m["variant"], m["quant"], m["mirror"], m["nw"], m["ni"]) ==
            (system, regime, mirror, int(nw), int(ni)), "case key")
    W, D = range(int(nw)), range(int(ni))
    require(system in ("S", "A", "A0", "F"), "unknown variant")
    anderson = system in ("A", "A0")
    rigid = system == "F"
    R = {tuple(edge) for edge in m["R"]}
    require(all(i in W and j in W for i, j in R), "edge")
    if cls in ("KT", "S4", "S5"):
        require(all((i, i) in R for i in W), "reflexivity")
    if cls in ("KB", "S5"):
        require(all((j, i) in R for i, j in R), "symmetry")
    if cls in ("S4", "S5"):
        require(all((i, k) in R for i, j in R for h, k in R if j == h), "transitivity")
    succ = [{v for a, v in R if a == w} for w in W]
    E = [set(m["E"][str(w)]) for w in W]
    require(all(e and e <= set(D) and (regime == "act" or e == set(D)) for e in E), "E")
    bit = lambda w, x: 1 << (x if rigid else w * len(D) + x)
    props = range(1 << (len(D) if rigid else len(W) * len(D)))
    top = len(props)-1
    P, visible = [], []
    for w in W:
        pairs = [(v, y) for v in sorted(succ[w]) for y in D]
        require([list(p) for p in pairs] == m["rpairs"][str(w)], "pair order")
        indices = set(m["P_indices"][str(w)])
        if rigid:
            P.append(indices)
        else:
            P.append({f for f in props if sum(1 << i for i, p in enumerate(pairs)
                                              if f & bit(*p)) in indices})
        mask = 0
        for v in succ[w]:
            for y in E[v]:
                mask |= bit(v, y)
        visible.append(mask)
        require(P[w] <= set(props), "indices")
        require(all((top ^ f) not in P[w] for f in P[w]), "A1a")
        if not anderson:
            require(len(P[w])*2 == len(props), "A1")
        require(all(f & mask & ~g for f in P[w] for g in props if g not in P[w]), "A2")
    for i, j in R:
        require(P[i] <= P[j], "A4a" if anderson else "A4")
        if system == "A":  # archived A is the strengthened version
            require(P[j] <= P[i], "A4b")

    def necessary(w, f, x):
        return all(f & bit(v, x) for v in succ[w])

    def essence(w, f, x):
        if anderson:
            return all(necessary(w, g, x) == (not (f & visible[w] & ~g)) for g in props)
        return bool(f & bit(w, x)) and all(not (f & visible[w] & ~g)
                                           for g in props if g & bit(w, x))

    def ne(w, x):
        return all(all(any(f & bit(v, y) for y in E[v]) for v in succ[w])
                   for f in props if essence(w, f, x))

    def god(w, x):
        if anderson:
            return all((f in P[w]) == necessary(w, f, x) for f in props)
        return all(f & bit(w, x) for f in P[w])

    def extension(name, fn):
        table = [{x for x in D if fn(w, x)} for w in W]
        require(all(table[w] == set(m[name][str(w)]) for w in W), name)
        return table

    def encode(table, w):
        return sum(bit(v, x) for v in ([w] if rigid else W) for x in table[v])

    G, NE = extension("G", god), extension("NE", ne)
    Q = [bool(E[w] & G[w]) for w in W]
    result = {}
    for w in W:
        g, n = encode(G, w), encode(NE, w)
        require((top ^ g if mirror == "b" else g) in P[w], "A3")
        require((top ^ n if mirror == "c" else n) in P[w], "A5")
        c, cs = all(Q[v] for v in succ[w]), all(not Q[v] for v in succ[w])
        result[w] = dict(P1=not Q[w] or c, P1s=Q[w] or cs, P2=not cs, P2s=not c,
                         C=c, Cs=cs, MC=succ[w] <= {w}, PG=g in P[w],
                         T1=all(f & visible[w] for f in P[w]),
                         T2=all(essence(w, g, x) for x in E[w] & G[w]))
    return result


def main(folder):
    witnesses = json.loads((folder/"witnesses.json").read_text(encoding="utf8"))
    with (folder/"cases.csv").open(encoding="utf8", newline="") as f:
        cases = list(csv.DictReader(f))
    checked = 0
    for row in cases:
        key = "|".join(row[k] for k in ("variant", "cls", "quant", "mirror", "nw", "ni"))
        records = witnesses.get(key, {})
        require({c for c, val in row.items() if val == "x"} == set(records), key)
        for c, rec in records.items():
            table = evaluate(key, json.dumps(rec["model"], sort_keys=True))
            require(not table[rec["world"]][c], f"{key} {c}")
            checked += 1
    require(checked > 0 and checked == sum(map(len, witnesses.values())), "witness count")
    print(f"Verified {checked} countermodels in {len(witnesses)} cases with refutations.")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]/"verification/grid")
