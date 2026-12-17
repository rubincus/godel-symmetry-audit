"""E01 (ejemplo y contraejemplo): consistencia de las variantes directas.

Para cada variante (S Scott, A Anderson, F extensional, G0 manuscrito de 1970),
clase de marcos, regimen de cuantificacion y tamano (nw, ni), busca el primer
marco no isomorfo donde la teoria tiene un modelo de Kripke finito y lo guarda.
S, A y F deben tener modelo en toda clase desde (1,1); G0 no debe tener ninguno
(la inconsistencia hallada por Benzmuller y Woltzenlogel Paleo en 2013).
"""
META = {
    "id": "E01",
    "titulo": "Consistencia de S, A y F e inconsistencia de G0 en modelos finitos",
    "claims": ["A1", "A2", "A3", "A4", "A5", "D1", "D2", "D3", "A1a", "A4b", "D1A", "D2A", "T0"],
    "tipo": "ejemplo",
    "prefiere": "cpu",
}


def _tarea(args):
    import sys, time
    sys.path.insert(0, args["root"])
    from common import homl
    t = time.perf_counter()
    R, mdl = homl.consistent_in_class(args["nw"], args["ni"], args["cls"], args["variant"],
                                      args["quant"], "none", frame_list=args["frames"])
    return {**{k: args[k] for k in ("variant", "cls", "quant", "nw", "ni")},
            "sat": R is not None, "frame": sorted(R) if R else None,
            "resumen": homl.model_summary(mdl), "n_frames": len(args["frames"]),
            "segundos": time.perf_counter() - t}


def run(ctx):
    import os
    from common import homl
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tareas = []
    for variant in ("S", "A", "F", "G0"):
        for cls in homl.FRAME_CLASSES:
            for quant in ("pos", "act"):
                sizes = homl.size_grid(ctx.mode, cls)
                if variant == "A" and quant == "act":
                    sizes = [s for s in sizes if s[0] * s[1] <= 9]
                for (nw, ni) in sizes:
                    fr = list(homl.frames(nw, cls))
                    tareas.append({"root": root, "variant": variant, "cls": cls, "quant": quant,
                                   "nw": nw, "ni": ni, "frames": fr})
    filas = homl.run_pool(ctx, _tarea, tareas)
    filas.sort(key=lambda r: (r["variant"], r["cls"], r["quant"], r["nw"], r["ni"]))
    ctx.save_csv("E01_consistencia.csv",
                 ["variant", "cls", "quant", "nw", "ni", "sat", "frame", "resumen", "n_frames", "segundos"],
                 [[r[c] for c in ("variant", "cls", "quant", "nw", "ni", "sat", "frame", "resumen", "n_frames", "segundos")]
                  for r in filas])
    # cierre
    for variant, ids in (("S", ["A1", "A2", "A3", "A4", "A5", "D1", "D2", "D3"]),
                         ("A", ["A1a", "A4b", "D1A", "D2A"]), ("F", ["D1"])):
        sub = [r for r in filas if r["variant"] == variant]
        frac = sum(r["sat"] for r in sub) / max(1, len(sub))
        for cid in ids:
            ctx.check(cid, f"fraccion de (clase, regimen, tamano) con modelo finito de {variant}", frac, 1.0,
                      op=">=", tipo="ejemplo")
    g0 = [r for r in filas if r["variant"] == "G0"]
    ctx.check("T0", "numero de modelos finitos del manuscrito de 1970 (se espera 0)",
              sum(r["sat"] for r in g0), 0, op="<=", tipo="contraejemplo")
    # tamano minimo por variante y clase
    minimos = {}
    for r in filas:
        if r["sat"]:
            key = (r["variant"], r["cls"], r["quant"])
            minimos.setdefault(key, (r["nw"], r["ni"]))
    ctx.save_json("E01_tamano_minimo.json", {"|".join(k): v for k, v in minimos.items()})
    return {"n_tareas": len(filas), "sat_G0": sum(r["sat"] for r in g0),
            "sat_SAF": sum(r["sat"] for r in filas if r["variant"] != "G0")}
