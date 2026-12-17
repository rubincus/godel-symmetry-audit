"""E09 (modelacion): censo de marcos con el criterio estructural, en GPU.

Del teorema de estructura (E04) y de L5 se sigue, para la variante S
posibilista en modelos finitos, un criterio puramente combinatorio:

  un marco (W, R) admite un modelo de S  <=>  existe v: W -> W con
      v(w) en R(w),  R(v(w)) = {v(w)},  y  w R u  =>  v(u) = v(w).

En tal modelo G es no vacia exactamente en los mundos w con R(w) = {w}. Por
tanto, mundo a mundo: P1 vale siempre; P1* falla en todo mundo sin Dios;
P2 vale siempre; P2* vale si algun sucesor u tiene R(u) distinto de {u};
C vale si |R(w)| = 1; MC vale si R(w) = {w}.

T13  El criterio coincide con el solver: para todos los marcos etiquetados de
     nw <= 3 (y nw = 4 en modo full) la satisfacibilidad segun z3 es igual al
     criterio, con ni = 1 y ni = 2.
M4   Censo exhaustivo en GPU de los 2^(nw^2) marcos etiquetados hasta nw = 5
     (33 554 432 relaciones): fraccion de marcos que admiten modelo por clase
     y fraccion de mundos donde vale cada enunciado; rendimiento en marcos/s.
"""
META = {
    "id": "E09",
    "titulo": "Censo exhaustivo de marcos en GPU con el criterio estructural de S",
    "claims": ["T13", "M4"],
    "tipo": "modelacion",
    "prefiere": "gpu",
    "vram_gb": 4,
}


def _z3_sat(args):
    import sys
    sys.path.insert(0, args["root"])
    from common import homl
    out = []
    for bits in args["bits"]:
        nw = args["nw"]
        R = frozenset((w, v) for w in range(nw) for v in range(nw) if bits >> (w * nw + v) & 1)
        st, _, _ = homl.satisfiable(nw, args["ni"], R, "S", "pos", "none")
        out.append((bits, st == "sat"))
    return out


def criterio(R, nw: int, torch):
    """R: tensor int64 de relaciones codificadas bit (w*nw+v). Devuelve (admite, filas) donde
    filas es un diccionario de tensores (N, nw) booleanos por enunciado."""
    N = R.shape[0]
    full = (1 << nw) - 1
    rows = [(R >> (nw * w)) & full for w in range(nw)]            # R(w) como mascara
    reflonly = [rows[w] == (1 << w) for w in range(nw)]           # R(w) = {w}
    reflonly_mask = torch.zeros_like(R)
    for v in range(nw):
        reflonly_mask |= reflonly[v].to(torch.int64) << v
    cand = [rows[w] & reflonly_mask for w in range(nw)]            # candidatos a testigo de w
    # componentes debiles: cierre de la relacion simetrizada
    sym = [rows[w].clone() for w in range(nw)]
    for w in range(nw):
        for v in range(nw):
            sym[v] |= ((rows[w] >> v) & 1) << w
        sym[w] |= 1 << w
    for _ in range(3):                                             # 2^3 >= nw pasos
        new = [s.clone() for s in sym]
        for w in range(nw):
            for v in range(nw):
                hit = (sym[w] >> v) & 1
                new[w] |= torch.where(hit.bool(), sym[v], torch.zeros_like(sym[v]))
        sym = new
    admite = torch.ones(N, dtype=torch.bool, device=R.device)
    for w in range(nw):
        inter = torch.full_like(R, full)
        for u in range(nw):
            inu = ((sym[w] >> u) & 1).bool()
            inter = torch.where(inu, inter & cand[u], inter)
        admite &= inter != 0
    filas = {}
    god = [reflonly[w] for w in range(nw)]                         # exists x G x en w
    p2s = []
    c = []
    for w in range(nw):
        some_nogod = torch.zeros(N, dtype=torch.bool, device=R.device)
        for u in range(nw):
            some_nogod |= (((rows[w] >> u) & 1).bool() & ~god[u])
        p2s.append(some_nogod)
        pc = torch.zeros(N, dtype=torch.int64, device=R.device)
        for u in range(nw):
            pc += (rows[w] >> u) & 1
        c.append(pc == 1)
    filas["P1"] = torch.stack([torch.ones(N, dtype=torch.bool, device=R.device)] * nw, 1)
    filas["P1s"] = torch.stack(god, 1)                            # falla exactamente donde no hay Dios
    filas["P2"] = filas["P1"].clone()
    filas["P2s"] = torch.stack(p2s, 1)
    filas["C"] = torch.stack(c, 1)
    filas["MC"] = torch.stack(god, 1)
    clases = {}
    refl = torch.ones(N, dtype=torch.bool, device=R.device)
    symm = torch.ones(N, dtype=torch.bool, device=R.device)
    trans = torch.ones(N, dtype=torch.bool, device=R.device)
    for w in range(nw):
        refl &= ((rows[w] >> w) & 1).bool()
        for v in range(nw):
            rwv = ((rows[w] >> v) & 1).bool()
            symm &= ~rwv | ((rows[v] >> w) & 1).bool()
            trans &= ~rwv | ((rows[v] & ~rows[w]) == 0)
    clases["K"] = torch.ones(N, dtype=torch.bool, device=R.device)
    clases["KT"] = refl
    clases["KB"] = symm
    clases["S4"] = refl & trans
    clases["S5"] = refl & symm & trans
    return admite, filas, clases


def run(ctx):
    import os, time
    from common import homl
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        import torch
        dev = ctx.torch_device(tf32=False)
    except ImportError:
        # sin torch el censo corre en numpy: aritmetica entera exacta, mismos numeros, menor velocidad
        from common import np_torch as torch
        dev = torch.device("cpu")
        print("E09: torch no esta instalado; el censo usa numpy en CPU", flush=True)
    # T13: criterio vs z3 en marcos etiquetados
    nw_check = [2, 3] if ctx.mode == "pilot" else [2, 3, 4]
    comparaciones = []
    desac = 0
    for nw in nw_check:
        for ni in (1, 2):
            if nw == 4 and ni == 2 and ctx.mode == "pilot":
                continue
            todos = list(range(1 << (nw * nw)))
            if nw == 4:
                todos = todos[:: 4 if ni == 1 else 16]            # muestreo sistematico de 2^16 marcos
            chunks = [todos[i::ctx.pool_workers(len(todos))] for i in range(ctx.pool_workers(len(todos)))]
            res = homl.run_pool(ctx, _z3_sat, [{"root": root, "nw": nw, "ni": ni, "bits": c} for c in chunks],
                                f"z3 vs criterio nw={nw} ni={ni}")
            sat = {}
            for lst in res:
                for bits, s in lst:
                    sat[bits] = s
            R = torch.tensor(sorted(sat), dtype=torch.int64, device=dev)
            adm, _, _ = criterio(R, nw, torch)
            adm = adm.cpu().tolist()
            d = sum(int(adm[i] != sat[b]) for i, b in enumerate(sorted(sat)))
            desac += d
            comparaciones.append([nw, ni, len(sat), sum(sat.values()), int(sum(adm)), d])
    ctx.save_csv("E09_criterio_vs_z3.csv", ["nw", "ni", "marcos", "sat_z3", "admite_criterio", "desacuerdos"], comparaciones)
    ctx.check("T13", "marcos etiquetados donde el criterio estructural y z3 discrepan (se espera 0)", desac, 0, op="<=",
              tipo="ejemplo")
    # M4: censo en GPU
    nws = [3, 4] if ctx.mode == "pilot" else [3, 4, 5]
    censo = []
    t_total = 0.0
    n_total = 0
    for nw in nws:
        N = 1 << (nw * nw)
        bloque = ctx.pick(1 << 16, 1 << 22)
        acc = {cls: {"n": 0, "admite": 0, **{c: 0 for c in ("P1", "P1s", "P2", "P2s", "C", "MC")}, "mundos": 0}
               for cls in homl.FRAME_CLASSES}
        t0 = time.perf_counter()
        for inicio in range(0, N, bloque):
            R = torch.arange(inicio, min(N, inicio + bloque), dtype=torch.int64, device=dev)
            adm, filas, clases = criterio(R, nw, torch)
            for cls, msk in clases.items():
                m = msk & adm
                acc[cls]["n"] += int(msk.sum())
                acc[cls]["admite"] += int(m.sum())
                acc[cls]["mundos"] += int(m.sum()) * nw
                for c, tab in filas.items():
                    acc[cls][c] += int(tab[m].sum())
            if dev.type == "cuda":
                torch.cuda.synchronize()
            ctx.progress(n_total + min(N, inicio + bloque), sum(1 << (k * k) for k in nws), f"censo nw={nw}")
        dt = time.perf_counter() - t0
        t_total += dt
        n_total += N
        for cls, a in acc.items():
            censo.append([nw, cls, a["n"], a["admite"], a["admite"] / max(1, a["n"])] +
                         [a[c] / max(1, a["mundos"]) for c in ("P1", "P1s", "P2", "P2s", "C", "MC")] + [dt])
    ctx.save_csv("E09_censo.csv", ["nw", "cls", "marcos", "admiten_S", "frac_admiten", "P1", "P1s", "P2", "P2s", "C", "MC",
                                   "segundos_nw"], censo)
    tasa = n_total / max(1e-9, t_total)
    ctx.check("M4", "marcos evaluados por segundo en el censo (se espera >= 1e5 en GPU, >= 1e4 en CPU)", tasa,
              1e4 if dev.type != "cuda" else 1e5, op=">=", tipo="modelacion")
    # en las clases simetricas, MC = 1 y C = 1 en todos los mundos de los marcos que admiten modelo
    # conteo cerrado: los mundos con el mismo destino t forman un bloque; un bloque de m mundos
    # tiene m elecciones de destino y, entre los otros m - 1 mundos, flechas libres segun la clase.
    # a(n) = sum_{m=1..n} C(n-1, m-1) b(m) a(n-m), a(0) = 1.
    from math import comb
    pre = {0: 1, 1: 1, 2: 4, 3: 29, 4: 355}                       # preordenes etiquetados
    bloque_cfg = {"K": lambda m: m * 2 ** ((m - 1) ** 2),
                  "KT": lambda m: m * 2 ** ((m - 1) * (m - 2)),
                  "S4": lambda m: m * pre[m - 1],
                  "KB": lambda m: 1 if m == 1 else 0,
                  "S5": lambda m: 1 if m == 1 else 0}
    rec = []
    desv_rec = 0
    for cls, b in bloque_cfg.items():
        a = [1]
        for n in range(1, 6):
            a.append(sum(comb(n - 1, m - 1) * b(m) * a[n - m] for m in range(1, n + 1)))
        for r in censo:
            if r[1] == cls:
                rec.append([cls, r[0], r[3], a[r[0]]])
                desv_rec += abs(r[3] - a[r[0]])
    ctx.save_csv("E09_recurrencia.csv", ["cls", "nw", "admiten_censo", "admiten_recurrencia"], rec)
    ctx.check("M4", "diferencia entre el censo exhaustivo y la recurrencia por bloques (se espera 0)", desv_rec, 0,
              op="<=", tipo="modelacion")
    sim = [r for r in censo if r[1] in ("KB", "S5") and r[3] > 0]
    ctx.check("M4", "desviacion de MC = 1 y C = 1 en mundos de marcos simetricos que admiten S",
              max([abs(1 - r[10]) + abs(1 - r[9]) for r in sim] or [0.0]), 1e-12, op="<=", tipo="modelacion")
    ctx.save_json("E09_resumen.json", {"device": str(dev), "marcos_total": n_total, "segundos": t_total, "tasa": tasa})
    return {"marcos": n_total, "tasa_marcos_s": tasa, "desacuerdos": desac, "device": str(dev)}
