"""E03 (ejemplo exhaustivo): los lemas de reduccion que usa el motor.

L1  Dependencia local: bajo A2, P_w(f) depende solo de la restriccion de f a
    R(w) x D. Se comprueba con una codificacion NO reducida (variables P_w(f)
    para toda intension completa f) buscando un modelo de {A1, A2} que viole
    la igualdad P_w(f) = P_w(g) para algun par f, g con la misma restriccion.
L3  Esencia (S y G0): f ess x en w  <->  f_w(x) [solo S] y, para todo v en R(w) y
    todo y existente en v, f_v(y) -> (v, y) = (w, x). Se compara con la
    definicion literal (conjuncion sobre todas las g) en todas las intensiones.
L4  Esencia (Anderson): f ess x en w <-> para todo v en R(w): {y en E_v : f_v y} = {x}.
L5  Existencia necesaria (S, posibilista): NE_w(x) <-> R(w) incluido en {w};
    (Anderson): NE_w(x) es verdadera en todo mundo.
"""
META = {
    "id": "E03",
    "titulo": "Lemas de reduccion: localidad de P, forma cerrada de esencia y de NE",
    "claims": ["L1", "L3", "L4", "L5"],
    "tipo": "ejemplo",
    "prefiere": "cpu",
}


def _l1(args):
    """Codificacion no reducida de {A1, A2} y busqueda de violacion de la localidad."""
    import sys, itertools
    sys.path.insert(0, args["root"])
    import z3
    from common import homl
    nw, ni, R = args["nw"], args["ni"], args["R"]
    m = nw * ni
    succ = {w: [v for (u, v) in R if u == w] for w in range(nw)}
    P = {w: [z3.Bool(f"Pf_{w}_{f}") for f in range(1 << m)] for w in range(nw)}
    full = (1 << m) - 1

    def bit(f, w, x):
        return bool(f >> (w * ni + x) & 1)

    def incl(w, f, g):          # nec(all x. f x -> g x) en w
        return all((not bit(f, v, y)) or bit(g, v, y) for v in succ[w] for y in range(ni))

    s = z3.Solver()
    for w in range(nw):
        for f in range(1 << m):
            s.add(P[w][f ^ full] == z3.Not(P[w][f]))
            for g in range(1 << m):
                if f != g and incl(w, f, g):
                    s.add(z3.Implies(P[w][f], P[w][g]))
    # violacion: f, g iguales en R(w) x D pero P distinta
    viol = []
    for w in range(nw):
        mask = 0
        for v in succ[w]:
            for y in range(ni):
                mask |= 1 << (v * ni + y)
        for f in range(1 << m):
            for g in range(f + 1, 1 << m):
                if (f & mask) == (g & mask):
                    viol.append(P[w][f] != P[w][g])
    if not viol:
        return {"nw": nw, "ni": ni, "R": sorted(R), "viola": False, "pares": 0}
    s.add(z3.Or(viol))
    return {"nw": nw, "ni": ni, "R": sorted(R), "viola": s.check() == z3.sat, "pares": len(viol)}


def _l345(args):
    import sys
    sys.path.insert(0, args["root"])
    import z3
    from common import homl
    nw, ni, R, variant, quant = args["nw"], args["ni"], args["R"], args["variant"], args["quant"]
    enc = homl.Encoder(nw, ni, R, variant, quant, "none")
    n_ess = n_ess_bad = n_ne = n_ne_bad = 0

    def iff_holds(a, b):
        e = enc.Iff(a, b)
        if e is True:
            return True
        if e is False:
            return False
        s = z3.Solver()
        s.add(z3.Not(e))
        if quant == "act":
            for w in range(nw):
                s.add(z3.Or(enc.E[w]))
        return s.check() == z3.unsat

    for w in range(nw):
        for x in range(ni):
            for phi in enc.all_phi():
                n_ess += 1
                if not iff_holds(enc.ess(w, phi, x), enc.ess_bruteforce(w, phi, x)):
                    n_ess_bad += 1
            n_ne += 1
            ne_def = enc.NE(w, x, brute=True)
            if variant == "A":
                cerrada = True
            elif variant == "G0":                 # la propiedad vacia es esencia de todo: NE <-> R(w) vacio
                cerrada = len(enc.succ[w]) == 0
            else:
                rw = all(v == w for v in enc.succ[w])
                if quant == "pos":
                    cerrada = rw
                else:
                    cerrada = enc.And(rw, enc.Imp(w in enc.succ[w], enc.E[w][x]))
            if not iff_holds(ne_def, cerrada):
                n_ne_bad += 1
    return {"variant": variant, "quant": quant, "nw": nw, "ni": ni, "R": sorted(R),
            "n_ess": n_ess, "n_ess_bad": n_ess_bad, "n_ne": n_ne, "n_ne_bad": n_ne_bad}


def run(ctx):
    import os
    from common import homl
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    mmax = ctx.pick(4, 6)
    sizes = [(nw, ni) for nw in (1, 2, 3) for ni in (1, 2, 3) if nw * ni <= mmax]
    # L1
    tareas = [{"root": root, "nw": nw, "ni": ni, "R": R} for (nw, ni) in sizes for R in homl.frames(nw, "K")]
    ctx.log(f"L1: {len(tareas)} marcos con codificacion completa (m <= {mmax})")
    res1 = homl.run_pool(ctx, _l1, tareas, "L1 localidad")
    viol = sum(r["viola"] for r in res1)
    pares = sum(r["pares"] for r in res1)
    ctx.save_csv("E03_L1_localidad.csv", ["nw", "ni", "R", "viola", "pares"],
                 [[r[c] for c in ("nw", "ni", "R", "viola", "pares")] for r in res1])
    ctx.check("L1", "marcos con un modelo de {A1,A2} que viola la localidad de P (se espera 0)", viol, 0,
              op="<=", tipo="ejemplo")
    # L3, L4, L5
    tareas = []
    for variant in ("S", "G0", "A"):
        for quant in ("pos", "act"):
            for (nw, ni) in sizes:
                for R in homl.frames(nw, "K"):
                    tareas.append({"root": root, "nw": nw, "ni": ni, "R": R, "variant": variant, "quant": quant})
    res = homl.run_pool(ctx, _l345, tareas, "L3-L5 esencia y NE")
    ctx.save_csv("E03_L345_esencia_NE.csv", ["variant", "quant", "nw", "ni", "R", "n_ess", "n_ess_bad", "n_ne", "n_ne_bad"],
                 [[r[c] for c in ("variant", "quant", "nw", "ni", "R", "n_ess", "n_ess_bad", "n_ne", "n_ne_bad")] for r in res])
    bad_S = sum(r["n_ess_bad"] for r in res if r["variant"] in ("S", "G0"))
    bad_A = sum(r["n_ess_bad"] for r in res if r["variant"] == "A")
    bad_ne = sum(r["n_ne_bad"] for r in res)
    tot_S = sum(r["n_ess"] for r in res if r["variant"] in ("S", "G0"))
    tot_A = sum(r["n_ess"] for r in res if r["variant"] == "A")
    ctx.check("L3", f"discrepancias forma cerrada vs definicion de esencia (S, G0) en {tot_S} casos", bad_S, 0,
              op="<=", tipo="ejemplo")
    ctx.check("L4", f"discrepancias forma cerrada vs definicion de esencia (Anderson) en {tot_A} casos", bad_A, 0,
              op="<=", tipo="ejemplo")
    ctx.check("L5", "discrepancias de la forma cerrada de NE (S: R(w) en {w}; G0: R(w) vacio; A: siempre)", bad_ne, 0,
              op="<=", tipo="ejemplo")
    return {"L1_marcos": len(res1), "L1_pares": pares, "ess_S": tot_S, "ess_A": tot_A,
            "ne_casos": sum(r["n_ne"] for r in res)}
