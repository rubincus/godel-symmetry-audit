"""E10 (modelacion): el codificador SMT contra la semantica literal, mundo por mundo.

Para cada marco etiquetado de tamano pequeno, cada sistema (S, A), cada regimen de
cuantificacion y cada teoria (completa y con un axioma retirado), se compara:
  - si la teoria tiene modelo sobre el marco, y
  - para cada enunciado (P1, P1*, C, C*, MC) y cada mundo, si algun modelo lo falsa ahi,
entre common/literal.py (enumeracion de todas las familias de intensiones, definiciones
tal como estan escritas) y el codificador de homl.py sobre intensiones completas. La
comparacion por mundo y por axioma retirado es la que detecta errores como el de la
ablacion de A2 de la version 1.4, que una comparacion de marcos con modelo no ve.

Tambien se verifica el testigo de Anderson con P(~G): R(0) = {0,1}, R(1) = {0}, D = {x},
P_0 = P_1 = {f : f_0(x)}; G vale solo en 1 y C* falla en 0.
"""
META = {
    "id": "E10",
    "titulo": "Codificador SMT contra la semantica literal, por mundo y por axioma retirado",
    "claims": ["V2", "V3"],
    "tipo": "modelacion",
    "prefiere": "cpu",
}

CLAIMS = ("P1", "P1s", "C", "Cs", "MC")
AX = {"S": ["A1", "A2", "A3", "A4", "A5"], "A": ["A1", "A2", "A3", "A4", "A4b", "A5"]}


def _tarea(args):
    import sys, time
    sys.path.insert(0, args["root"])
    from common import homl, literal
    t = time.perf_counter()
    nw, ni, V, q, drop = args["nw"], args["ni"], args["variant"], args["quant"], tuple(args["drop"])
    dis, comp = [], 0
    for R in args["frames"]:
        sem = literal.Sem(nw, ni, R, V, q, "none", drop=drop)
        sat_l, fal_l = sem.falsifiable(CLAIMS)
        rep = None
        # el codificador decide cada (enunciado, mundo) por separado
        import z3
        s = z3.Solver()
        enc = homl.Encoder(nw, ni, R, V, q, "none", solver=s, drop=drop, full=True)
        enc.add_axioms()
        sat_z = s.check() == z3.sat
        comp += 1
        if sat_z != sat_l:
            dis.append(("sat", sorted(R), sat_l, sat_z))
        if not (sat_z and sat_l):
            continue
        for c in CLAIMS:
            for w in range(nw):
                e = enc.Not(enc.claim(c, w))
                if e is False:
                    fz = False
                elif e is True:
                    fz = True
                else:
                    s.push(); s.add(e); fz = s.check() == z3.sat; s.pop()
                comp += 1
                if fz != fal_l[(c, w)]:
                    dis.append((c, w, sorted(R), fal_l[(c, w)], fz))
    return {"variant": V, "quant": q, "drop": "|".join(drop) or "-", "nw": nw, "ni": ni, "marcos": len(args["frames"]),
            "comparaciones": comp, "desacuerdos": len(dis), "ejemplo": str(dis[0]) if dis else "-",
            "segundos": time.perf_counter() - t}


def _testigo_anderson_b():
    """Evalua literalmente el testigo de Anderson con P(~G) del Teorema 6.1(iv)."""
    from common import literal
    R = frozenset({(0, 0), (0, 1), (1, 0)})
    sem = literal.Sem(2, 1, R, "A", "pos", "b")
    sem.E = {0: (0,), 1: (0,)}
    P = frozenset(p for p in sem.props if (0, 0) in p)
    sem.P = {0: P, 1: P}
    ok = all(sem.local_ok(w, sem.P[w]) for w in range(2)) and sem.global_ok()
    return ok and (not sem.G(0, 0)) and sem.G(1, 0) and (not sem.claim("Cs", 0))


def _local_vs_completo(args):
    """Con todos los axiomas, la codificacion local (una variable por restriccion a R(w) x D) y la
    codificacion sobre intensiones completas deben decidir lo mismo en cada marco."""
    import sys
    sys.path.insert(0, args["root"])
    from common import homl
    dis = comp = 0
    for R in args["frames"]:
        a = homl.frame_report(args["nw"], args["ni"], R, args["variant"], args["quant"], "none", CLAIMS + ("PG",))
        b = homl.frame_report(args["nw"], args["ni"], R, args["variant"], args["quant"], "none", CLAIMS + ("PG",),
                              full=True)
        comp += 1 + len(CLAIMS) + 1
        dis += (a["sat"] != b["sat"]) + len(set(a["cm"]) ^ set(b["cm"]))
    return {"comparaciones": comp, "desacuerdos": dis}


def run(ctx):
    import os
    from common import literal
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # tamanos: hasta 3 pares con todas las teorias; (2,2) solo en marcos reflexivos y simetricos y sin
    # retirar A1 (sin A1 hay 2^16 familias por mundo)
    casos = []
    sizes = [(1, 1), (1, 2), (2, 1)] if ctx.mode == "pilot" else [(1, 1), (1, 2), (2, 1), (1, 3)]
    for (nw, ni) in sizes:
        fr = list(literal.labelled_frames(nw))
        for V in ("S", "A"):
            for q in ("pos", "act"):
                if q == "act" and nw * ni > 2:
                    continue
                for drop in [()] + [(a,) for a in AX[V]]:
                    casos.append({"root": root, "nw": nw, "ni": ni, "variant": V, "quant": q, "drop": drop, "frames": fr})
    if ctx.mode != "pilot":
        # tres mundos y un individuo, todas las relaciones, con las teorias que conservan A1 y A2
        # (sin ellos hay 256 familias candidatas por mundo y 2^24 combinaciones por marco)
        fr3 = list(literal.labelled_frames(3))
        bloques = [fr3[i:i + 64] for i in range(0, len(fr3), 64)]
        for V in ("S", "A"):
            for drop in [()] + [(a,) for a in AX[V] if a not in ("A1", "A2")]:
                for bl in bloques:
                    casos.append({"root": root, "nw": 3, "ni": 1, "variant": V, "quant": "pos", "drop": drop, "frames": bl})
        s5 = [frozenset({(0, 0), (1, 1)}), frozenset({(0, 0), (1, 1), (0, 1), (1, 0)})]
        for V in ("S", "A"):
            for drop in [(), ("A2",), ("A3",), ("A5",)]:
                for R in s5:
                    casos.append({"root": root, "nw": 2, "ni": 2, "variant": V, "quant": "pos", "drop": drop, "frames": [R]})
    casos.sort(key=lambda c: -(1 << (c["nw"] * c["ni"])) * len(c["frames"]))
    filas = __import__("common.homl", fromlist=["run_pool"]).run_pool(ctx, _tarea, casos, "literal")
    cols = ["variant", "quant", "drop", "nw", "ni", "marcos", "comparaciones", "desacuerdos", "ejemplo", "segundos"]
    # une los bloques de un mismo caso
    unidos = {}
    for r in filas:
        k = (r["variant"], r["quant"], r["drop"], r["nw"], r["ni"])
        u = unidos.setdefault(k, dict(r, marcos=0, comparaciones=0, desacuerdos=0, segundos=0.0, ejemplo="-"))
        for c in ("marcos", "comparaciones", "desacuerdos", "segundos"):
            u[c] += r[c]
        if r["ejemplo"] != "-":
            u["ejemplo"] = r["ejemplo"]
    filas = [unidos[k] for k in sorted(unidos)]
    ctx.save_csv("E10_literal_vs_smt.csv", cols, [[r[c] for c in cols] for r in filas])
    total = sum(r["comparaciones"] for r in filas)
    dis = sum(r["desacuerdos"] for r in filas)
    ctx.check("V2", "desacuerdos entre la semantica literal y el codificador SMT (se espera 0)", dis, 0, op="<=",
              tipo="modelacion")
    ctx.check("V2", "comparaciones realizadas (teoria con modelo, y enunciado por mundo)", total,
              ctx.pick(pilot=500, full=5000), op=">=", tipo="modelacion")
    ctx.check("V3", "testigo de Anderson con P(~G): axiomas literales, G solo en 1, C* falla en 0 (1 = si)",
              float(_testigo_anderson_b()), 1, op=">=", tipo="contraejemplo")
    # prueba de mutacion: la codificacion local con A2 retirado en Anderson, tamano (2,1), debe
    # discrepar de la semantica literal (es el error de la version 1.4); si no discrepa, la
    # comparacion no tiene poder para detectarlo
    from common import homl as _h
    mut = 0
    for R in literal.labelled_frames(2):
        sem = literal.Sem(2, 1, R, "A", "pos", "none", drop=("A2",))
        _, fal = sem.falsifiable(("P1", "C"))
        rep = _h.frame_report(2, 1, R, "A", "pos", "none", ("P1", "C"), drop=("A2",), full=False)
        for c in ("P1", "C"):
            mut += (any(fal[(c, w)] for w in range(2)) != (c in rep["cm"]))
    ctx.check("V2", "mutacion: desacuerdos de la codificacion local sin A2 frente a la literal (se espera >= 1)", mut, 1,
              op=">=", tipo="contraejemplo")
    # codificacion local contra codificacion completa, con todos los axiomas
    lv = []
    for (nw, ni) in ([(2, 1), (2, 2)] if ctx.mode == "pilot" else [(2, 1), (2, 2), (3, 1), (2, 3)]):
        fr = list(literal.labelled_frames(nw))
        for V in ("S", "A"):
            for q in ("pos", "act"):
                lv.append({"root": root, "nw": nw, "ni": ni, "variant": V, "quant": q, "frames": fr})
    rl = __import__("common.homl", fromlist=["run_pool"]).run_pool(ctx, _local_vs_completo, lv, "local vs completo")
    lc, ld = sum(r["comparaciones"] for r in rl), sum(r["desacuerdos"] for r in rl)
    ctx.check("V2", "desacuerdos entre la codificacion local y la completa con todos los axiomas (se espera 0)", ld, 0,
              op="<=", tipo="modelacion")
    ctx.save_json("E10_resumen.json", {"comparaciones": total, "desacuerdos": dis, "casos": len(filas),
                                       "local_vs_completo_comparaciones": lc, "local_vs_completo_desacuerdos": ld,
                                       "mutacion_local_sin_A2_desacuerdos": mut})
    return {"comparaciones": total, "desacuerdos": dis}
