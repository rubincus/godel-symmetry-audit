"""E08 (contraejemplo): contramodelos minimos, en JSON y como figura.

Para cada enunciado que la rejilla refuta, busca el contramodelo de menor
tamano (nw, ni) en orden lexicografico y lo dibuja: mundos como nodos, R como
flechas, la extension de G y de NE en cada mundo y el testigo principal de la
positividad. Estos son los objetos que el articulo muestra en lugar de
argumentos dialecticos: P1* falla en K y KT para S; el colapso falla en K, KT
y S4; C falla fuera de las clases simetricas; en la variante A la positividad
no es principal; en S_b la positividad no es principal.
"""
META = {
    "id": "E08",
    "titulo": "Contramodelos minimos de P1*, C, MC y de la principalidad",
    "claims": ["T3", "T4", "T5", "C3", "T11"],
    "tipo": "contraejemplo",
    "prefiere": "cpu",
}

OBJETIVOS = [  # (variant, cls, quant, mirror, claim)
    ("S", "K", "pos", "none", "P1s"), ("S", "KT", "pos", "none", "P1s"), ("S", "S4", "pos", "none", "P1s"),
    ("S", "K", "pos", "none", "C"), ("S", "KT", "pos", "none", "MC"), ("S", "S4", "pos", "none", "MC"),
    ("S", "K", "act", "none", "P1s"), ("S", "KB", "pos", "none", "P2s"),
    ("A", "KB", "pos", "none", "MC"), ("A", "K", "pos", "none", "PRIN"), ("A", "K", "pos", "none", "P1s"),
    ("F", "K", "pos", "none", "MC"),
    ("S", "K", "pos", "b", "PRIN"), ("S", "S5", "pos", "c", "C"), ("A", "S5", "pos", "b", "C"),
]


def _tarea(args):
    import sys, time
    sys.path.insert(0, args["root"])
    from common import homl
    t = time.perf_counter()
    V, cls, q, mir, claim = args["objetivo"]
    for (nw, ni) in args["sizes"]:
        if claim == "PRIN":          # se busca un modelo de la teoria con P no principal
            st, info = homl.valid_in_class(nw, ni, cls, V, q, mir, "PRIN")
        else:
            st, info = homl.valid_in_class(nw, ni, cls, V, q, mir, claim)
        if st == "countermodel":
            R, w, mdl = info
            return {"objetivo": args["objetivo"], "nw": nw, "ni": ni, "w": w, "modelo": mdl,
                    "segundos": time.perf_counter() - t}
    return {"objetivo": args["objetivo"], "nw": None, "ni": None, "w": None, "modelo": None,
            "segundos": time.perf_counter() - t}


def _dibujar(ctx, fila, nombre):
    import math
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch
    mdl = fila["modelo"]
    nw = mdl["nw"]
    fig, ax = plt.subplots(figsize=(4.6, 3.4))
    pos = {w: (math.cos(2 * math.pi * w / nw - math.pi / 2), math.sin(2 * math.pi * w / nw - math.pi / 2))
           for w in range(nw)}
    if nw == 1:
        pos = {0: (0.0, 0.0)}
    for (a, b) in mdl["R"]:
        xa, ya = pos[a]
        xb, yb = pos[b]
        if a == b:
            ax.annotate("", xy=(xa + 0.18, ya + 0.22), xytext=(xa - 0.18, ya + 0.22),
                        arrowprops=dict(arrowstyle="->", connectionstyle="arc3,rad=-1.6", lw=0.9))
        else:
            ax.add_patch(FancyArrowPatch((xa, ya), (xb, yb), arrowstyle="->", mutation_scale=12,
                                         shrinkA=14, shrinkB=14, lw=0.9,
                                         connectionstyle="arc3,rad=0.15"))
    for w in range(nw):
        x, y = pos[w]
        G = "".join(str(i) for i in mdl["G"][w]) or "∅"
        NE = "".join(str(i) for i in mdl["NE"][w]) or "∅"
        E = "".join(str(i) for i in mdl["E"][w])
        wit = mdl["P_principal"][w]
        wtxt = f"P@{wit}" if wit else "P non-principal"
        ax.scatter([x], [y], s=900, c="#dbe7f3" if mdl["G"][w] else "white", edgecolors="k", zorder=3)
        ax.text(x, y, f"$w_{w}$", ha="center", va="center", fontsize=10, zorder=4)
        ax.text(x + 0.42, y, f"G={G}  NE={NE}\nE={E}\n{wtxt}", ha="left", va="center", fontsize=6.5)
    V, cls, q, mir, claim = fila["objetivo"]
    ax.set_title(f"{V} / {cls} / {q} / {mir}: counter-model of {claim} at $w_{fila['w']}$", fontsize=8)
    ax.set_xlim(-1.6, 2.6)
    ax.set_ylim(-1.6, 1.6)
    ax.set_aspect("equal")
    ax.axis("off")
    ctx.savefig(fig, nombre)
    plt.close(fig)


def run(ctx):
    import os
    from common import homl
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sizes = [(1, 1), (1, 2), (2, 1), (2, 2), (1, 3)] if ctx.mode == "pilot" else \
            [(1, 1), (1, 2), (2, 1), (1, 3), (2, 2), (3, 1), (1, 4), (2, 3), (3, 2), (4, 1), (3, 3), (4, 2)]
    tareas = [{"root": root, "objetivo": o, "sizes": sizes} for o in OBJETIVOS]
    filas = homl.run_pool(ctx, _tarea, tareas, "contramodelos")
    filas.sort(key=lambda r: OBJETIVOS.index(tuple(r["objetivo"])))
    out = []
    hallados = 0
    for i, r in enumerate(filas):
        V, cls, q, mir, claim = r["objetivo"]
        nombre = f"E08_{i + 1:02d}_{V}_{cls}_{q}_{mir}_{claim}"
        if r["modelo"] is not None:
            hallados += 1
            _dibujar(ctx, r, nombre)
            ctx.save_json(nombre + ".json", r["modelo"])
        out.append([V, cls, q, mir, claim, r["nw"], r["ni"], r["w"], homl.model_summary(r["modelo"]), r["segundos"]])
    ctx.save_csv("E08_contramodelos.csv", ["variant", "cls", "quant", "mirror", "claim", "nw", "ni", "w", "modelo", "segundos"], out)

    def tam(V, cls, q, mir, claim):
        for r in filas:
            if tuple(r["objetivo"]) == (V, cls, q, mir, claim):
                return (r["nw"] or 99) * (r["ni"] or 99)
        return 99 * 99

    ctx.check("T3", "tamano nw*ni del contramodelo minimo de P1* en S/K (se espera 2: dos mundos, un individuo)",
              tam("S", "K", "pos", "none", "P1s"), 2, op="<=", tipo="contraejemplo")
    ctx.check("T4", "tamano del contramodelo minimo del colapso en S/KT (se espera 2)",
              tam("S", "KT", "pos", "none", "MC"), 2, op="<=", tipo="contraejemplo")
    ctx.check("T5", "tamano del contramodelo minimo de C en S/K (se espera <= 2)",
              tam("S", "K", "pos", "none", "C"), 2, op="<=", tipo="contraejemplo")
    ctx.check("C3", "tamano del modelo minimo de Anderson con P no principal (se espera <= 4)",
              tam("A", "K", "pos", "none", "PRIN"), 4, op="<=", tipo="contraejemplo")
    ctx.check("T11", "tamano del modelo minimo de S_b, necesariamente no principal (se espera 3)",
              tam("S", "K", "pos", "b", "PRIN"), 3, op="<=", tipo="contraejemplo")
    return {"objetivos": len(filas), "hallados": hallados}
