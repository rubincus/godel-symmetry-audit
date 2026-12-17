"""E04 (ejemplo y contraejemplo): estructura de la positividad en modelos finitos.

T2 (teorema de estructura): en todo modelo finito de {A1, A2, A3, A4} de la
variante S, la positividad en cada mundo es principal: existe un par (v*, x*)
con v* en R(w) tal que P_w(f) <-> f_{v*}(x*). Consecuencias que tambien se
comprueban: el par es el mismo en toda la componente accesible (A4 + A1),
G es no vacia solo en v* y alli vale {x*}, y P(G) se cumple.

Contraejemplos que muestran que las hipotesis hacen falta:
 - sin A3 hay modelos de {A1, A2, A4} con P_w no principal (familia mayoritaria
   sobre tres o mas atomos); con A6 (conjuncion) en lugar de A3 vuelve la
   principalidad, porque un ultrafiltro finito es principal;
 - en la variante A (Anderson, A1 de una sola direccion) la principalidad
   falla aun con A3.
"""
META = {
    "id": "E04",
    "titulo": "Positividad principal en modelos finitos de S y necesidad de A3",
    "claims": ["T2", "C2", "C3"],
    "tipo": "ejemplo",
    "prefiere": "cpu",
}


def _tarea(args):
    import sys, time
    sys.path.insert(0, args["root"])
    from common import homl
    t = time.perf_counter()
    st, info = homl.valid_in_class(args["nw"], args["ni"], args["cls"], args["variant"], args["quant"],
                                   args["mirror"], "PRIN", drop=args["drop"], frame_list=args["frames"])
    return {**{k: args[k] for k in ("variant", "cls", "quant", "mirror", "nw", "ni")}, "drop": "|".join(args["drop"]),
            "principal_siempre": st == "valid", "contraejemplo": homl.model_summary(info[2]) if info else "-",
            "segundos": time.perf_counter() - t}


def run(ctx):
    import os
    from common import homl
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    casos = [("S", "none", ()), ("S", "none", ("A5",)), ("S", "none", ("A3",)), ("S", "none+conj", ("A3",)),
             ("A", "none", ())]
    tareas = []
    for variant, mirror, drop in casos:
        for cls in ("K", "KT", "KB", "S5"):
            for quant in ("pos", "act"):
                for (nw, ni) in homl.size_grid(ctx.mode, cls):
                    if "conj" in mirror and nw * ni > 8:
                        continue
                    if variant == "A" and quant == "act" and nw * ni > 9:
                        continue
                    for bl in homl.blocks(list(homl.frames(nw, cls)), nw, ni):
                        tareas.append({"root": root, "variant": variant, "cls": cls, "quant": quant, "mirror": mirror,
                                       "drop": drop, "nw": nw, "ni": ni, "frames": bl})
    tareas.sort(key=lambda t: -(len(t["frames"]) * (1 << (t["nw"] * t["ni"]))))
    partes = homl.run_pool(ctx, _tarea, tareas, "principalidad")
    # une los bloques de marcos de cada caso: principal siempre si ningun bloque trae contraejemplo
    unidos = {}
    for p_ in partes:
        key = tuple(p_[k] for k in ("variant", "cls", "quant", "mirror", "drop", "nw", "ni"))
        u = unidos.setdefault(key, dict(p_, segundos=0.0, principal_siempre=True, contraejemplo="-"))
        u["segundos"] += p_["segundos"]
        if not p_["principal_siempre"]:
            u["principal_siempre"] = False
            if u["contraejemplo"] == "-":
                u["contraejemplo"] = p_["contraejemplo"]
    filas = sorted(unidos.values(), key=lambda r: (r["variant"], r["mirror"], r["drop"], r["cls"], r["quant"], r["nw"], r["ni"]))
    cols = ["variant", "cls", "quant", "mirror", "drop", "nw", "ni", "principal_siempre", "contraejemplo", "segundos"]
    ctx.save_csv("E04_principalidad.csv", cols, [[r[c] for c in cols] for r in filas])
    full = [r for r in filas if r["variant"] == "S" and r["drop"] == "" and r["mirror"] == "none"]
    sinA5 = [r for r in filas if r["variant"] == "S" and r["drop"] == "A5"]
    sinA3 = [r for r in filas if r["variant"] == "S" and r["drop"] == "A3" and r["mirror"] == "none"]
    conj = [r for r in filas if "conj" in r["mirror"]]
    and_ = [r for r in filas if r["variant"] == "A"]
    ctx.check("T2", "casos (clase, regimen, tamano) de S con algun modelo no principal (se espera 0)",
              sum(not r["principal_siempre"] for r in full), 0, op="<=", tipo="ejemplo")
    ctx.check("T2", "idem sin A5: la principalidad no depende de A5 (se espera 0)",
              sum(not r["principal_siempre"] for r in sinA5), 0, op="<=", tipo="ejemplo")
    # contraejemplo: sin A3, con ni >= 3 en un mundo reflexivo, debe aparecer una familia no principal
    grandes = [r for r in sinA3 if r["nw"] * r["ni"] >= 3]
    ctx.check("C2", "casos sin A3 con un modelo no principal (se espera >= 1)",
              sum(not r["principal_siempre"] for r in grandes), 1, op=">=", tipo="contraejemplo")
    ctx.check("C2", "casos sin A3 pero con A6 que admiten un modelo no principal (se espera 0)",
              sum(not r["principal_siempre"] for r in conj), 0, op="<=", tipo="ejemplo")
    ctx.check("C3", "casos de Anderson con un modelo no principal (se espera >= 1)",
              sum(not r["principal_siempre"] for r in and_), 1, op=">=", tipo="contraejemplo")
    return {"n_tareas": len(filas)}
