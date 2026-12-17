"""E07 (ejemplo, contraejemplo y teorema): la teoria espejo b, P(~G) en lugar de P(G).

T10  En la variante S con A3* = P(~G) y A4 se deriva nec ~exists x G x en K
     (el argumento inverso es valido): se comprueba que Cs no tiene
     contramodelo en ningun tamano donde la teoria tiene modelos.
T11  S_b tiene modelos finitos, pero solo con ni >= 3 en un mundo reflexivo
     (o |R(w)| x ni >= 3): la positividad debe ser una familia maximal
     intersecante no principal (por ejemplo la familia mayoritaria).
T12  S_b + A6 (conjuncion de positivas) no tiene modelos finitos: un
     ultrafiltro finito es principal y entonces P(G) vale, contra P(~G).
Ademas se registra, para la variante A, en que clases S_b es consistente y si
deriva Cs (en S5 lo hace en la rejilla de E05).
"""
META = {
    "id": "E07",
    "titulo": "Ateismo godeliano: consistencia y validez del argumento inverso con P(~G)",
    "claims": ["T10", "T11", "T12"],
    "tipo": "contraejemplo",
    "prefiere": "cpu",
}


def _tarea(args):
    import sys, time
    sys.path.insert(0, args["root"])
    from common import homl
    t = time.perf_counter()
    V, cls, q, mir, nw, ni = (args[k] for k in ("variant", "cls", "quant", "mirror", "nw", "ni"))
    fr = args["frames"]
    R, mdl = homl.consistent_in_class(nw, ni, cls, V, q, mir, frame_list=fr)
    row = {"variant": V, "cls": cls, "quant": q, "mirror": mir, "nw": nw, "ni": ni, "consistente": R is not None,
           "modelo": homl.model_summary(mdl), "principal": None, "Cs": "-", "PG": "-"}
    if R is not None:
        row["principal"] = all(v is not None for v in mdl["P_principal"].values())
        for c in ("Cs", "PG"):
            st, _ = homl.valid_in_class(nw, ni, cls, V, q, mir, c, frame_list=fr)
            row[c] = "V" if st == "valid" else "x"
    row["segundos"] = time.perf_counter() - t
    return row


def run(ctx):
    import os
    from common import homl
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sizes = [(1, 1), (1, 2), (1, 3), (2, 1), (2, 2)] if ctx.mode == "pilot" else \
            [(1, 1), (1, 2), (1, 3), (1, 4), (1, 5), (2, 1), (2, 2), (2, 3), (3, 1), (3, 2), (3, 3), (4, 2)]
    tareas = []
    for V in ("S", "A"):
        for mir in ("b", "b+conj"):
            for cls in ("K", "KT", "KB", "S5"):
                for q in ("pos", "act"):
                    for (nw, ni) in sizes:
                        if "conj" in mir and nw * ni > 8:
                            continue
                        if V == "A" and (q == "act" or "conj" in mir) and nw * ni > 6:
                            continue
                        for bl in homl.blocks(list(homl.frames(nw, cls)), nw, ni):
                            tareas.append({"root": root, "variant": V, "cls": cls, "quant": q, "mirror": mir, "nw": nw,
                                           "ni": ni, "frames": bl})
    tareas.sort(key=lambda t: -(len(t["frames"]) * (1 << (t["nw"] * t["ni"]))))
    partes = homl.run_pool(ctx, _tarea, tareas, "espejo b")
    # une los bloques de marcos de cada caso: consistente si algun bloque tiene modelo; Cs y PG
    # son validos si ningun bloque consistente trae contramodelo; principal se lee del modelo hallado
    unidos = {}
    for p_ in partes:
        key = tuple(p_[k] for k in ("variant", "cls", "quant", "mirror", "nw", "ni"))
        u = unidos.get(key)
        if u is None:
            u = unidos[key] = dict(p_, segundos=0.0, consistente=False, modelo="-", principal=None, Cs="-", PG="-")
        u["segundos"] += p_["segundos"]
        if p_["consistente"]:
            if not u["consistente"]:
                u["consistente"], u["modelo"], u["principal"] = True, p_["modelo"], p_["principal"]
            else:
                u["principal"] = bool(u["principal"]) or bool(p_["principal"])
            for c in ("Cs", "PG"):
                u[c] = "x" if "x" in (u[c], p_[c]) else "V"
    filas = list(unidos.values())
    filas.sort(key=lambda r: (r["variant"], r["mirror"], r["cls"], r["quant"], r["nw"], r["ni"]))
    cols = ["variant", "cls", "quant", "mirror", "nw", "ni", "consistente", "principal", "Cs", "PG", "modelo", "segundos"]
    ctx.save_csv("E07_espejo_b.csv", cols, [[r[c] for c in cols] for r in filas])
    Sb = [r for r in filas if r["variant"] == "S" and r["mirror"] == "b"]
    con = [r for r in Sb if r["consistente"]]
    ctx.check("T11", "modelos de S_b con nw*ni <= 2 (se espera 0)", sum(r["consistente"] for r in Sb if r["nw"] * r["ni"] <= 2),
              0, op="<=", tipo="contraejemplo")
    ctx.check("T11", "casos de S_b con modelo (se espera >= 1, desde un mundo reflexivo con 3 individuos)",
              len(con), 1, op=">=", tipo="ejemplo")
    ctx.check("T11", "modelos de S_b con positividad principal (se espera 0)", sum(bool(r["principal"]) for r in con), 0,
              op="<=", tipo="contraejemplo")
    ctx.check("T10", "casos consistentes de S_b donde Cs (nec ~exists x G x) tiene contramodelo (se espera 0)",
              sum(r["Cs"] == "x" for r in con), 0, op="<=", tipo="ejemplo")
    Sbc = [r for r in filas if r["variant"] == "S" and r["mirror"] == "b+conj"]
    ctx.check("T12", "modelos finitos de S_b + A6 (se espera 0)", sum(r["consistente"] for r in Sbc), 0, op="<=",
              tipo="contraejemplo")
    Ab = [r for r in filas if r["variant"] == "A" and r["mirror"] == "b" and r["consistente"]]
    ctx.save_json("E07_anderson_b.json", [{k: r[k] for k in ("cls", "quant", "nw", "ni", "Cs", "PG", "principal")} for r in Ab])
    return {"n_tareas": len(filas), "S_b_consistentes": len(con), "A_b_consistentes": len(Ab)}
