"""E11 (ejemplo y contraejemplo): el espejo de clausura en el sistema de Anderson.

A1a (P(f) -> ~P(~f)) admite la positividad vacia, que satisface A1a, A2 y A2* por
vacuidad. La inconsistencia del espejo a aparece en Anderson cuando algun axioma
obliga a que exista una propiedad positiva: A3, o A5, que en Anderson es P(top).
Se decide la existencia de modelo de cuatro teorias en cada clase de marcos,
regimen de cuantificacion y tamano.
"""
META = {
    "id": "E11",
    "titulo": "Espejo de clausura en Anderson: positividad vacia y desglose por axiomas",
    "claims": ["V4"],
    "tipo": "contraejemplo",
    "prefiere": "cpu",
}

TEORIAS = {"A1a,A2,A2*": ("A3", "A3s", "A4", "A4b", "A5", "A5s", "A6"),
           "A1a,A2,A2*,A3": ("A3s", "A4", "A4b", "A5", "A5s", "A6"),
           "A1a,A2,A2*,A5": ("A3", "A3s", "A4", "A4b", "A5s", "A6"),
           "A completo + A2*": ("A3s", "A5s", "A6")}


def _tarea(args):
    import sys
    sys.path.insert(0, args["root"])
    from common import homl
    R, _ = homl.consistent_in_class(args["nw"], args["ni"], args["cls"], "A", args["quant"], "a",
                                    drop=TEORIAS[args["teoria"]])
    return {**{k: args[k] for k in ("teoria", "quant", "cls", "nw", "ni")}, "con_modelo": R is not None}


def run(ctx):
    import os
    from common import homl
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sizes = [(1, 1), (2, 1), (2, 2)] if ctx.mode == "pilot" else [(1, 1), (1, 2), (2, 1), (2, 2), (3, 1), (3, 2), (2, 3)]
    tareas = [{"root": root, "teoria": t, "quant": q, "cls": cls, "nw": nw, "ni": ni}
              for t in TEORIAS for q in ("pos", "act") for cls in homl.FRAME_CLASSES for (nw, ni) in sizes]
    filas = homl.run_pool(ctx, _tarea, tareas, "espejo a en Anderson")
    cols = ["teoria", "quant", "cls", "nw", "ni", "con_modelo"]
    filas.sort(key=lambda r: [str(r[c]) for c in cols])
    ctx.save_csv("E11_anderson_espejo_a.csv", cols, [[r[c] for c in cols] for r in filas])
    res = []
    for t in TEORIAS:
        con = sum(r["con_modelo"] for r in filas if r["teoria"] == t)
        sin = sum(not r["con_modelo"] for r in filas if r["teoria"] == t)
        res.append([t, con, sin])
    ctx.save_csv("E11_resumen.csv", ["teoria", "combinaciones_con_modelo", "combinaciones_sin_modelo"], res)
    d = {r[0]: r for r in res}
    ctx.check("V4", "combinaciones sin modelo de {A1a, A2, A2*} (positividad vacia; se espera 0)",
              d["A1a,A2,A2*"][2], 0, op="<=", tipo="ejemplo")
    ctx.check("V4", "combinaciones con modelo de {A1a, A2, A2*} mas A3, mas A5 o mas todo A (se espera 0)",
              sum(d[t][1] for t in TEORIAS if t != "A1a,A2,A2*"), 0, op="<=", tipo="contraejemplo")
    return {"combinaciones_por_teoria": len(filas) // len(TEORIAS)}
