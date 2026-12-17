"""E06 (contraejemplo y ejemplo): que postulado produce cada asimetria.

Para los enunciados centrales (P1, C, MC, T1, PG, T2) y cada variante y clase
se calcula el conjunto de postulados individualmente necesarios por ablacion:
un axioma es necesario para un enunciado si, al omitirlo, aparece un
contramodelo.

Revision 1.5. Las ablaciones de S y A se codifican sobre intensiones
completas (Encoder(full=True)). La codificacion local, con una variable por
restriccion a R(w) x D, presupone el lema de localidad, que depende de A2, y
fija G falso en mundos irreflexivos, lo que depende de A1 y A2. Con ella, al
retirar A2 seguia impuesta la localidad y se perdian contramodelos: por
ejemplo el de C en Anderson sobre R = {(0,0),(1,1)} con dos individuos y
P_0 = P_1 = {f : f_1(a)}, que esta version reproduce y verifica. F ya es
extensional y no cambia. Los nucleos insatisfacibles de z3 dejaron de
guardarse: no son minimos y el articulo no los usa.
"""
META = {
    "id": "E06",
    "titulo": "Postulados necesarios por ablacion y nucleos insatisfacibles",
    "claims": ["T7", "T8", "T9", "V1"],
    "tipo": "contraejemplo",
    "prefiere": "cpu",
}

AXIOMAS = {"S": ["A1", "A2", "A3", "A4", "A5"], "A": ["A1", "A2", "A3", "A4", "A4b", "A5"], "F": ["A1", "A2", "A3", "A4", "A5"]}
CASOS = [  # (variant, cls, claim)
    ("S", "K", "P1"), ("S", "KT", "P1"), ("S", "KB", "P1"), ("S", "KB", "C"), ("S", "S5", "C"),
    ("S", "KB", "MC"), ("S", "S5", "MC"), ("S", "K", "T1"), ("S", "K", "PG"), ("S", "K", "T2"),
    ("A", "K", "P1"), ("A", "KT", "P1"), ("A", "KB", "C"), ("A", "S5", "C"),
    ("F", "K", "C"), ("F", "K", "P1"), ("F", "K", "MC"),
]


def _tarea(args):
    import sys, time
    sys.path.insert(0, args["root"])
    from common import homl
    t = time.perf_counter()
    V, cls, claim, nw, ni, q = (args[k] for k in ("variant", "cls", "claim", "nw", "ni", "quant"))
    fr = args["frames"]
    full = V != "F"
    base, _ = homl.valid_in_class(nw, ni, cls, V, q, "none", claim, frame_list=fr, full=full)
    necesarios, ablaciones, testigos = [], {}, {}
    if base == "valid":
        for ax in AXIOMAS[V]:
            st, info = homl.valid_in_class(nw, ni, cls, V, q, "none", claim, drop=(ax,), frame_list=fr, full=full)
            ablaciones[ax] = st
            if st == "countermodel":
                necesarios.append(ax)
                testigos[ax] = f"w={info[1]} " + homl.model_summary(info[2])
    return {"variant": V, "cls": cls, "quant": q, "claim": claim, "nw": nw, "ni": ni, "valido": base,
            "necesarios": "|".join(necesarios), "ablaciones": ablaciones, "testigos": testigos,
            "segundos": time.perf_counter() - t}


def _contramodelo_dictamen():
    """Anderson sin A2 sobre R = {(0,0),(1,1)}, D = {a, b}: el motor debe hallar un contramodelo de C
    y el modelo explicito P_0 = P_1 = {f : f_1(a)} debe satisfacer A1a, A3, A4a, A4b y A5, violar A2
    y falsar C en el mundo 0. Devuelve (hallado_por_z3, modelo_explicito_verificado)."""
    import z3
    from common import homl
    R = frozenset({(0, 0), (1, 1)})
    rep = homl.frame_report(2, 2, R, "A", "pos", "none", ("C",), drop=("A2",), full=True)
    hallado = "C" in rep["cm"]

    def con_modelo(drop, negar_c):
        s = z3.Solver()
        e = homl.Encoder(2, 2, R, "A", "pos", "none", solver=s, drop=drop, full=True)
        e.add_axioms()
        bit = e.rpos[0][(1, 0)]                       # par (mundo 1, individuo a)
        for w in range(2):
            for k in range(len(e.P[w])):
                s.add(e.P[w][k] == bool(k >> bit & 1))
        if negar_c:
            c0 = e.claim("C", 0)
            s.add(z3.BoolVal(not c0) if isinstance(c0, bool) else z3.Not(c0))
        return s.check() == z3.sat

    ok = con_modelo(("A2",), True) and not con_modelo((), False)
    return hallado, ok


def run(ctx):
    import os
    from common import homl
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sizes = [(2, 2)] if ctx.mode == "pilot" else [(2, 2), (3, 2), (2, 3), (3, 3)]
    tareas = []
    for (V, cls, claim) in CASOS:
        for q in ("pos", "act"):
            for (nw, ni) in sizes:
                tareas.append({"root": root, "variant": V, "cls": cls, "claim": claim, "quant": q, "nw": nw, "ni": ni,
                               "frames": list(homl.frames(nw, cls))})
    filas = homl.run_pool(ctx, _tarea, tareas, "ablaciones")
    filas.sort(key=lambda r: (r["variant"], r["cls"], r["claim"], r["quant"], r["nw"], r["ni"]))
    cols = ["variant", "cls", "quant", "claim", "nw", "ni", "valido", "necesarios", "ablaciones", "testigos",
            "segundos"]
    ctx.save_csv("E06_postulados.csv", cols, [[r[c] for c in cols] for r in filas])

    def nec(V, cls, claim, q="pos"):
        rs = [r for r in filas if (r["variant"], r["cls"], r["claim"], r["quant"]) == (V, cls, claim, q)]
        top = max(rs, key=lambda r: r["nw"] * r["ni"])
        return set(top["necesarios"].split("|")) - {""}, top["valido"]

    # T7 (H1): A5 necesario para P1 en S; A3 no
    n_p1, v_p1 = nec("S", "K", "P1")
    ctx.check("T7", "P1 valido en S/K (1 = si)", float(v_p1 == "valid"), 1, op=">=", tipo="ejemplo")
    ctx.check("T7", "A5 es necesario para P1 en S/K (1 = si)", float("A5" in n_p1), 1, op=">=", tipo="contraejemplo")
    ctx.save_json("E06_P1_necesarios_S_K.json", sorted(n_p1))
    # T8 (H2): colapso en KB necesita A5 y no A3 ni A4
    n_mc, v_mc = nec("S", "KB", "MC")
    ctx.check("T8", "MC valido en S/KB (1 = si)", float(v_mc == "valid"), 1, op=">=", tipo="ejemplo")
    ctx.check("T8", "postulados necesarios para el colapso contenidos en {A1, A2, A5} (1 = si)",
              float(n_mc <= {"A1", "A2", "A5"}), 1, op=">=", tipo="contraejemplo")
    ctx.check("T8", "A5 necesario para el colapso (1 = si)", float("A5" in n_mc), 1, op=">=", tipo="contraejemplo")
    # T9: T1 necesita A1 y A2 y nada mas
    n_t1, v_t1 = nec("S", "K", "T1")
    ctx.check("T9", "postulados necesarios para T1 contenidos en {A1, A2} (1 = si)", float(n_t1 <= {"A1", "A2"}), 1,
              op=">=", tipo="contraejemplo")
    ctx.save_json("E06_necesarios.json", {f"{r['variant']}|{r['cls']}|{r['claim']}|{r['quant']}|{r['nw']}x{r['ni']}":
                                          {"necesarios": r["necesarios"], "testigos": r["testigos"], "valido": r["valido"]}
                                          for r in filas})
    # dictamen: A2 es individualmente necesario para C en Anderson sobre marcos simetricos
    hallado, ok = _contramodelo_dictamen()
    ctx.check("V1", "z3 halla un contramodelo de C en A sin A2 sobre R = identidad, tamano (2,2) (1 = si)",
              float(hallado), 1, op=">=", tipo="contraejemplo")
    ctx.check("V1", "el modelo P_0 = P_1 = {f : f_1(a)} cumple A1a, A3, A4a, A4b, A5, viola A2 y falsa C en 0 (1 = si)",
              float(ok), 1, op=">=", tipo="contraejemplo")
    n_c, v_c = nec("A", "KB", "C")
    ctx.check("V1", "A2 individualmente necesario para C en A/KB posibilista (1 = si)", float("A2" in n_c), 1,
              op=">=", tipo="contraejemplo")
    return {"n_tareas": len(filas), "A_KB_C_pos_necesarios": sorted(n_c)}
