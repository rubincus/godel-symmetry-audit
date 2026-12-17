"""E02 (contraejemplo y teorema): el espejo de clausura es inconsistente.

Teorema T1 del dossier: A1 (exclusividad), A2 (positividad cerrada hacia
arriba) y A2* (negatividad cerrada hacia arriba) son conjuntamente
insatisfacibles en toda logica modal normal, con cualquier regimen de
cuantificacion y sin usar A3, A4 ni A5. En la variante de Anderson A1 tiene
una sola direccion y admite la positividad vacia, de modo que alli el
teorema necesita A3 (P(G)) y se comprueba con A3 presente.

Tres verificaciones independientes:
 1. busqueda de modelos finitos de {A1, A2, A2*} sola (los demas axiomas se
    omiten) en todas las clases de marcos y tamanos: no debe haber ninguno;
 2. nucleos insatisfacibles: cada nucleo debe estar contenido en {A1, A2, A2s}
    (mas la no vacuidad de E en modo actualista);
 3. fuerza bruta combinatoria sin solver: sobre un algebra de Boole finita de
    m atomos se enumeran las familias F con "exactamente uno de cada par
    complementario" y cerradas hacia arriba (familias maximales intersecantes)
    y se cuenta cuantas tienen ademas el complemento cerrado hacia arriba.
    El conteo de familias maximales intersecantes para m = 1..6 debe coincidir
    con 1, 2, 4, 12, 81, 2646 (OEIS A007363) y el de familias doblemente
    cerradas debe ser 0.
"""
META = {
    "id": "E02",
    "titulo": "Inconsistencia del espejo de clausura {A1, A2, A2*}",
    "claims": ["T1", "L2"],
    "tipo": "contraejemplo",
    "prefiere": "cpu",
}

DROP = ("A3", "A3s", "A4", "A4b", "A5", "A5s", "A6")
DROP_A = ("A3s", "A4", "A4b", "A5", "A5s", "A6")      # Anderson: A1 de una direccion admite P vacia; se conserva A3


def _tarea(args):
    import sys, time
    sys.path.insert(0, args["root"])
    from common import homl
    t = time.perf_counter()
    drop = DROP_A if args["variant"] == "A" else DROP
    R, _ = homl.consistent_in_class(args["nw"], args["ni"], args["cls"], args["variant"], args["quant"], "a",
                                    drop=drop, frame_list=args["frames"])
    cores = []
    for Rf in args["frames"][: args["n_cores"]]:
        st, core = homl.unsat_core(args["nw"], args["ni"], Rf, args["variant"], args["quant"], "a", drop=drop)
        cores.append(core if st == "unsat" else ["SAT"])
    return {**{k: args[k] for k in ("variant", "cls", "quant", "nw", "ni")}, "sat": R is not None,
            "cores": cores, "segundos": time.perf_counter() - t}


def _familias_rapido(m: int):
    """Enumera las familias F de subconjuntos de {0..m-1} (mascaras de m bits) que
    contienen exactamente uno de cada par complementario (X, ~X) y son cerradas
    hacia arriba (familias maximales intersecantes). Devuelve (n_familias,
    n_doblemente_cerradas), donde doblemente cerrada significa que tambien el
    complemento {~X : X en F} es cerrado hacia arriba.

    Busqueda con poda: al meter e en F, ningun conjunto ya excluido puede contener
    a e; al excluir e, ningun conjunto ya incluido puede estar contenido en e."""
    N = 1 << m
    full = N - 1
    pares = [(X, X ^ full) for X in range(N) if X < (X ^ full)]
    n_mi = n_doble = 0
    dentro = []
    fuera = []

    def puede_entrar(e):
        return all(not (e & ~Z == 0) for Z in fuera)       # ningun excluido Z contiene a e

    def puede_salir(e):
        return all(not (Z & ~e == 0) for Z in dentro)      # ningun incluido Z cabe en e

    def rec(i):
        nonlocal n_mi, n_doble
        if i == len(pares):
            n_mi += 1
            # complemento cerrado hacia arriba: si X esta fuera y X <= Z entonces Z fuera
            Fset = set(dentro)
            for X in fuera:
                comp = full & ~X
                sub = comp
                while sub:
                    if (X | sub) in Fset:
                        return
                    sub = (sub - 1) & comp
            n_doble += 1
            return
        X, Y = pares[i]
        for e, ne in ((X, Y), (Y, X)):
            if (e & ~ne) == 0:                       # e cabe en su complemento: e no puede entrar
                continue
            if puede_entrar(e) and puede_salir(ne):
                dentro.append(e)
                fuera.append(ne)
                rec(i + 1)
                dentro.pop()
                fuera.pop()

    rec(0)
    return n_mi, n_doble


def run(ctx):
    import os
    from common import homl
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tareas = []
    for variant in ("S", "A", "F"):
        for cls in homl.FRAME_CLASSES:
            for quant in ("pos", "act"):
                for (nw, ni) in homl.size_grid(ctx.mode, cls):
                    if variant == "A" and quant == "act" and nw * ni > 9:
                        continue
                    tareas.append({"root": root, "variant": variant, "cls": cls, "quant": quant,
                                   "nw": nw, "ni": ni, "frames": list(homl.frames(nw, cls)),
                                   "n_cores": 3})
    filas = homl.run_pool(ctx, _tarea, tareas, "busqueda de modelos del espejo a")
    n_sat = sum(r["sat"] for r in filas)
    permitidos = {"A1", "A2", "A2s", "Enonvacio"}
    malos = 0
    for r in filas:
        perm = permitidos | ({"A3"} if r["variant"] == "A" else set())
        for c in r["cores"]:
            if not set(c) <= perm:
                malos += 1
    ctx.save_csv("E02_espejo_a.csv", ["variant", "cls", "quant", "nw", "ni", "sat", "cores", "segundos"],
                 [[r[c] for c in ("variant", "cls", "quant", "nw", "ni", "sat", "cores", "segundos")] for r in filas])
    ctx.check("T1", "modelos finitos de {A1, A2, A2*} (se espera 0)", n_sat, 0, op="<=", tipo="contraejemplo")
    ctx.check("T1", "nucleos insatisfacibles que usan algo fuera de {A1, A2, A2*} (A3 ademas en Anderson) (se espera 0)", malos, 0,
              op="<=", tipo="contraejemplo")
    # fuerza bruta combinatoria
    esperado = {1: 1, 2: 2, 3: 4, 4: 12, 5: 81, 6: 2646}
    mmax = ctx.pick(4, 6)
    conteos = []
    for m in range(1, mmax + 1):
        n_mi, n_doble = _familias_rapido(m)
        conteos.append([m, n_mi, esperado[m], n_doble])
        ctx.log(f"m={m}: maximales intersecantes {n_mi} (OEIS {esperado[m]}), doblemente cerradas {n_doble}")
    ctx.save_csv("E02_familias.csv", ["m", "maximales_intersecantes", "OEIS_A007363", "doblemente_cerradas"], conteos)
    desv = sum(abs(c[1] - c[2]) for c in conteos)
    ctx.check("L2", "desviacion del conteo de familias maximales intersecantes frente a OEIS A007363", desv, 0,
              op="<=", tipo="ejemplo")
    ctx.check("T1", "familias con positividad y negatividad cerradas hacia arriba (se espera 0)",
              sum(c[3] for c in conteos), 0, op="<=", tipo="contraejemplo")
    return {"n_tareas": len(filas), "modelos_espejo_a": n_sat, "nucleos_malos": malos, "m_max": mmax}
