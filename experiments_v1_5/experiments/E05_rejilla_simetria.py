"""E05 (modelacion): la rejilla de auditoria de simetria.

Para cada variante (S, A, F), clase de marcos (K, KT, KB, S4, S5), regimen de
cuantificacion (posibilista, actualista), teoria (directa o espejo b: P(~G) en
lugar de P(G); espejo c: P(~NE) en lugar de P(NE)) y tamano (nw, ni) se decide:

  consistente     hay un modelo finito del tamano dado;
  P1   nec(exists x G x -> nec exists x G x) en todo mundo de todo modelo;
  P1s  nec(~exists x G x -> nec ~exists x G x);
  P2   dia exists x G x;        P2s  dia ~exists x G x;
  C    nec exists x G x;        Cs   nec ~exists x G x;
  MC   colapso modal (R(w) incluido en {w});
  PG   P(G);  T1  P(f) -> dia exists x f x;  T2  G x -> G ess x.

Cada "valido" es "sin contramodelo de ese tamano"; cada "x" viene con un
contramodelo concreto que E08 dibuja. El veredicto final de cada celda es el
del mayor tamano calculado y la columna `estable` dice si los veredictos son
monotonos: un contramodelo hallado en un tamano persiste en los mayores.
"""
META = {
    "id": "E05",
    "titulo": "Rejilla de simetria: variante x clase x cuantificacion x espejo x enunciado",
    "claims": ["T3", "T4", "T5", "T6", "M1", "M2", "M3"],
    "tipo": "modelacion",
    "prefiere": "cpu",
}

CLAIMS = ("P1", "P1s", "P2", "P2s", "C", "Cs", "MC", "PG", "T1", "T2")


def _tarea(args):
    """Un bloque de marcos de una celda (variante, clase, cuantificacion, espejo, tamano).
    La teoria se codifica una vez por marco y cada enunciado se decide con push/pop."""
    import sys, time
    sys.path.insert(0, args["root"])
    from common import homl
    t = time.perf_counter()
    nw, ni, V, q, mir = (args[k] for k in ("nw", "ni", "variant", "quant", "mirror"))
    out = {"key": tuple(args[k] for k in ("variant", "cls", "quant", "mirror", "nw", "ni")),
           "sat": False, "cm": {}, "unknown": set()}
    for R in args["frames"]:
        pendientes = [c for c in CLAIMS if c not in out["cm"]]
        rep = homl.frame_report(nw, ni, R, V, q, mir, pendientes)
        out["sat"] = out["sat"] or rep["sat"]
        out["unknown"].update(rep["unknown"])
        for c, (w, mdl) in rep["cm"].items():
            out["cm"][c] = f"w={w} " + homl.model_summary(mdl)
    out["unknown"] = sorted(out["unknown"])
    out["segundos"] = time.perf_counter() - t
    return out


def _bloques(fr: list, nw: int, ni: int) -> list:
    """Parte los marcos de una celda en bloques de costo parecido: pocos marcos por bloque
    cuando cada marco es caro (dominios de 12 pares) y muchos cuando es barato."""
    por_bloque = 1 if nw * ni >= 12 else (8 if nw * ni >= 8 else 64)
    return [fr[i:i + por_bloque] for i in range(0, len(fr), por_bloque)]


def run(ctx):
    import os
    from common import homl
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tareas = []
    for V in ("S", "A", "F"):
        for cls in homl.FRAME_CLASSES:
            for q in ("pos", "act"):
                for mir in ("none", "b", "c"):
                    for (nw, ni) in homl.size_grid(ctx.mode, cls):
                        for bl in _bloques(list(homl.frames(nw, cls)), nw, ni):
                            tareas.append({"root": root, "variant": V, "cls": cls, "quant": q, "mirror": mir,
                                           "nw": nw, "ni": ni, "frames": bl})
    # las tareas grandes primero para equilibrar el pool
    tareas.sort(key=lambda t: -(len(t["frames"]) * (1 << (t["nw"] * t["ni"]))))
    partes = homl.run_pool(ctx, _tarea, tareas, "rejilla")
    # une los bloques de cada celda y tamano: consistente si algun marco tiene modelo; un
    # enunciado es valido si ningun bloque trae contramodelo
    filas_d = {}
    for p in partes:
        r = filas_d.setdefault(p["key"], {"sat": False, "cm": {}, "unknown": set(), "segundos": 0.0})
        r["sat"] = r["sat"] or p["sat"]
        r["unknown"].update(p["unknown"])
        r["segundos"] += p["segundos"]
        for c, txt in p["cm"].items():
            r["cm"].setdefault(c, txt)
    filas = []
    for key, r in filas_d.items():
        row = dict(zip(("variant", "cls", "quant", "mirror", "nw", "ni"), key))
        row["consistente"] = r["sat"]
        for c in CLAIMS:
            if not r["sat"]:
                row[c], row[c + "_cm"] = "-", "-"
            elif c in r["cm"]:
                row[c], row[c + "_cm"] = "x", r["cm"][c]
            else:
                row[c], row[c + "_cm"] = ("?" if c in r["unknown"] else "V"), "-"
        row["segundos"] = r["segundos"]
        filas.append(row)
    filas.sort(key=lambda r: (r["variant"], r["cls"], r["quant"], r["mirror"], r["nw"], r["ni"]))
    cols = ["variant", "cls", "quant", "mirror", "nw", "ni", "consistente"] + list(CLAIMS) + \
           [c + "_cm" for c in CLAIMS] + ["segundos"]
    ctx.save_csv("E05_rejilla_completa.csv", cols, [[r[c] for c in cols] for r in filas])
    # veredicto por celda (mayor tamano con modelos) y estabilidad
    celdas = {}
    for r in filas:
        key = (r["variant"], r["cls"], r["quant"], r["mirror"])
        celdas.setdefault(key, []).append(r)
    resumen = []
    inestables = 0
    for key, rs in celdas.items():
        con = [r for r in rs if r["consistente"]]
        if not con:
            resumen.append(list(key) + ["inconsistente"] + ["-"] * len(CLAIMS) + [True])
            continue
        top = max(con, key=lambda r: (r["nw"] * r["ni"], r["nw"]))
        # monotonia: un contramodelo hallado en (nw, ni) persiste en todo (nw', ni') >= (nw, ni),
        # porque un modelo se extiende con una componente aislada o un individuo mas; un
        # veredicto que pase de x a V al crecer el tamano delata un error
        estable = True
        for r1 in con:
            for r2 in con:
                if r1["nw"] <= r2["nw"] and r1["ni"] <= r2["ni"] and (r1["nw"], r1["ni"]) != (r2["nw"], r2["ni"]):
                    if any(r1[c] == "x" and r2[c] == "V" for c in CLAIMS):
                        estable = False
        inestables += (not estable)
        resumen.append(list(key) + [f"({top['nw']},{top['ni']})"] + [top[c] for c in CLAIMS] + [estable])
    ctx.save_csv("E05_rejilla_resumen.csv", ["variant", "cls", "quant", "mirror", "tamano_max"] + list(CLAIMS) + ["estable"],
                 resumen)
    R = {tuple(r[:4]): r for r in resumen}

    def ver(V, cls, q, mir, c):
        r = R.get((V, cls, q, mir))
        if r is None or r[4] == "inconsistente":
            return None
        return r[5 + CLAIMS.index(c)]

    # T3: en S directa, P1 vale en K, KT, KB, S4, S5 (posibilista y actualista); P1s falla en K y KT
    t3_ok = all(ver("S", cls, q, "none", "P1") == "V" for cls in homl.FRAME_CLASSES for q in ("pos", "act"))
    t3_cm = all(ver("S", cls, q, "none", "P1s") == "x" for cls in ("K", "KT", "S4") for q in ("pos", "act"))
    ctx.check("T3", "P1 valido en S en toda clase y regimen (1 = si)", float(t3_ok), 1, op=">=", tipo="ejemplo")
    ctx.check("T3", "P1s refutado en S en K, KT y S4 (1 = si)", float(t3_cm), 1, op=">=", tipo="contraejemplo")
    # T4: colapso modal en S en KB y S5, y no en K, KT, S4
    t4 = all(ver("S", cls, q, "none", "MC") == "V" for cls in ("KB", "S5") for q in ("pos", "act")) and \
         all(ver("S", cls, q, "none", "MC") == "x" for cls in ("K", "KT", "S4") for q in ("pos", "act"))
    ctx.check("T4", "colapso modal en S exactamente en las clases simetricas (1 = si)", float(t4), 1, op=">=",
              tipo="ejemplo")
    # T5: C (existencia necesaria) en S en KB/S5; en F en todas las clases; en A en KB/S5
    t5 = all(ver("S", cls, q, "none", "C") == "V" for cls in ("KB", "S5") for q in ("pos", "act")) and \
         all(ver("F", cls, "pos", "none", "C") == "V" for cls in homl.FRAME_CLASSES) and \
         all(ver("A", cls, "pos", "none", "C") == "V" for cls in ("KB", "S5"))
    ctx.check("T5", "existencia necesaria: S y A en clases simetricas, F en todas (1 = si)", float(t5), 1, op=">=",
              tipo="ejemplo")
    # T6: espejo c (P(~NE)): inconsistente en A y F (NE es la propiedad universal, L5) y consistente en S
    t6 = all(R.get((V, cls, "pos", "c"), [None] * 5)[4] == "inconsistente" for V in ("A", "F") for cls in homl.FRAME_CLASSES) \
         and all(R.get(("A", cls, "act", "c"), [None] * 5)[4] == "inconsistente" for cls in homl.FRAME_CLASSES) \
         and all(R.get(("S", cls, "pos", "c"), [None] * 5)[4] != "inconsistente" for cls in homl.FRAME_CLASSES) \
         and any(R.get(("F", cls, "act", "c"), [None] * 5)[4] not in (None, "inconsistente") for cls in homl.FRAME_CLASSES)
    ctx.check("T6", "espejo c (P(~NE)): inconsistente en A y en F posibilista, consistente en S y en F actualista (1 = si)",
              float(t6), 1, op=">=", tipo="contraejemplo")
    # M1..M3: estabilidad de veredictos y fraccion de celdas decididas
    ctx.check("M1", "celdas con un veredicto no monotono (x en un tamano y V en uno mayor; se espera 0)", inestables, 0,
              op="<=", tipo="modelacion")
    decididas = sum(1 for r in resumen if "?" not in r)
    ctx.check("M2", "fraccion de celdas sin veredicto desconocido", decididas / max(1, len(resumen)), 1.0, op=">=",
              tipo="modelacion")
    ctx.check("M3", "numero de celdas (variante x clase x regimen x teoria) auditadas", len(resumen), 90, op=">=",
              tipo="modelacion")
    return {"n_tareas": len(filas), "celdas": len(resumen), "inestables": inestables}
