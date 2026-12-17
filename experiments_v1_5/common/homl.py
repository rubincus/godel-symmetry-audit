"""Motor de modelos de Kripke finitos para argumentos ontologicos de orden superior.

Semantica. Un modelo es (W, R, D, E, P) con W = {0..nw-1} mundos, R la relacion
de accesibilidad, D = {0..ni-1} individuos (dominio constante), E[w] el conjunto
de los que existen en w (en modo posibilista E[w] = D) y P[w] el conjunto de
propiedades positivas en w. Las propiedades son intensiones: funciones
W x D -> {0,1}, codificadas como mascaras de bits sobre los pares (w, x) con
indice w*ni + x. Comprehension plena: toda intension es una propiedad.

Por el axioma A2 (clausura bajo implicacion necesaria) P[w] solo depende de la
restriccion de la intension a R(w) x D. El experimento E03 comprueba esa
reduccion por fuerza bruta contra la definicion completa; el resto del pack la
usa para que las variables del solver sean P[w][k] con k un indice sobre las
funciones R(w) x D -> {0,1}.

Variantes (clave `variant`):
  S  : Scott (1972). A1 P(~f) <-> ~P(f); A2 P(f) & nec(all x. f x -> g x) -> P(g);
       D1 G x <-> all f (P f -> f x); A3 P(G); D2 f ess x <-> f x & all g (g x ->
       nec(all y. f y -> g y)); D3 NE x <-> all f (f ess x -> nec(exists y. f y));
       A4 P(f) -> nec P(f); A5 P(NE).
  G0 : manuscrito de Godel de 1970: como S pero D2 sin el conjunto f x.
  A  : Anderson (1990). A1a P(f) -> ~P(~f); A2; D1A G x <-> all f (P f <-> nec f x);
       A3 P(G); D2A f ess x <-> all g (nec g x <-> nec(all y. f y -> g y)); D3;
       A4a P(f) -> nec P(f); A4b ~P(f) -> nec ~P(f); A5 P(NE).
  F  : positividad extensional, al modo de Fitting (2002): P[w] opera sobre
       extensiones X en D (rigidas); A1, A2, D1, D2, D3, A4, A5 con
       cuantificacion de propiedades extensional.

Espejos (clave `mirror`):
  none : teoria directa.
  a    : se agrega A2* (la negatividad N(f) := P(~f) tambien es cerrada hacia
         arriba): P(~f) & nec(all x. f x -> g x) -> P(~g).
  b    : A3 se reemplaza por A3* P(~G).
  c    : A5 se reemplaza por A5* P(~NE).
  conj : (modificador, se combina con los anteriores con "+") agrega A6:
         P(f) & P(g) -> P(f & g).

Cuantificacion (clave `quant`): "pos" posibilista (E[w] = D) o "act" actualista
(E[w] variable, no vacio; los cuantificadores de individuos corren sobre E).
"""
from __future__ import annotations

import itertools
from functools import lru_cache

import z3

FRAME_CLASSES = ("K", "KT", "KB", "S4", "S5")
VARIANTS = ("S", "G0", "A", "F")
MIRRORS = ("none", "a", "b", "c")
CLAIMS = ("P1", "P1s", "P2", "P2s", "C", "Cs", "MC", "PG", "T1")


# ----------------------------------------------------------------------------- marcos
def frame_in_class(nw: int, R: frozenset, cls: str) -> bool:
    refl = all((w, w) in R for w in range(nw))
    symm = all((v, w) in R for (w, v) in R)
    trans = all((w, u) in R for (w, v) in R for (v2, u) in R if v == v2)
    if cls == "K":
        return True
    if cls == "KT":
        return refl
    if cls == "KB":
        return symm
    if cls == "S4":
        return refl and trans
    if cls == "S5":
        return refl and symm and trans
    raise ValueError(cls)


def canonical(nw: int, R: frozenset) -> tuple:
    """Forma canonica bajo permutacion de mundos. Los mundos se agrupan por el
    invariante (grado de salida, grado de entrada, bucle) y solo se permuta
    dentro de cada grupo, lo que reduce las 120 permutaciones de nw = 5 a unas pocas."""
    outd = [0] * nw
    ind = [0] * nw
    loop = [0] * nw
    for (w, v) in R:
        outd[w] += 1
        ind[v] += 1
        if w == v:
            loop[w] = 1
    inv = [(outd[w], ind[w], loop[w]) for w in range(nw)]
    order = sorted(range(nw), key=lambda w: inv[w])
    groups = []
    for w in order:
        if groups and inv[groups[-1][0]] == inv[w]:
            groups[-1].append(w)
        else:
            groups.append([w])
    best = None
    for perms in itertools.product(*[itertools.permutations(g) for g in groups]):
        seq = [w for g in perms for w in g]          # seq[i] = mundo original en la posicion i
        pos = {w: i for i, w in enumerate(seq)}
        img = tuple(sorted((pos[w], pos[v]) for (w, v) in R))
        if best is None or img < best:
            best = img
    return (tuple(sorted(inv)),) + best


@lru_cache(maxsize=None)
def frames(nw: int, cls: str) -> tuple:
    """Marcos de nw mundos en la clase cls, uno por clase de isomorfismo."""
    if cls == "S5":
        return tuple(_equivalences(nw))
    if cls in ("KT", "S4"):
        free = [(w, v) for w in range(nw) for v in range(nw) if w != v]
        fixed = frozenset((w, w) for w in range(nw))
    elif cls == "KB":
        free = [(w, v) for w in range(nw) for v in range(w, nw)]
        fixed = frozenset()
    else:
        free = [(w, v) for w in range(nw) for v in range(nw)]
        fixed = frozenset()
    seen = set()
    out = []
    for bits in range(1 << len(free)):
        R = set(fixed)
        for i, p in enumerate(free):
            if bits >> i & 1:
                R.add(p)
                if cls == "KB":
                    R.add((p[1], p[0]))
        R = frozenset(R)
        if not frame_in_class(nw, R, cls):
            continue
        key = canonical(nw, R)
        if key in seen:
            continue
        seen.add(key)
        out.append(R)
    return tuple(out)


def _equivalences(nw: int):
    """Relaciones de equivalencia sobre nw puntos, una por tipo de particion."""
    out = []
    def parts(n, maxp):
        if n == 0:
            yield []
            return
        for p in range(min(n, maxp), 0, -1):
            for rest in parts(n - p, p):
                yield [p] + rest
    for shape in parts(nw, nw):
        R = set()
        start = 0
        for size in shape:
            block = range(start, start + size)
            for w in block:
                for v in block:
                    R.add((w, v))
            start += size
        out.append(frozenset(R))
    return out


def count_frames(nw: int, cls: str) -> int:
    return len(frames(nw, cls))


# ----------------------------------------------------------------------------- modelo
class Encoder:
    """Codifica una teoria sobre un marco fijo y expone sus formulas en z3."""

    def __init__(self, nw: int, ni: int, R, variant: str = "S", quant: str = "pos",
                 mirror: str = "none", solver: z3.Solver | None = None, track: bool = False,
                 drop: tuple = (), full: bool = False):
        assert variant in VARIANTS and quant in ("pos", "act")
        self.nw, self.ni, self.R = nw, ni, frozenset(R)
        self.variant, self.quant = variant, quant
        parts = mirror.split("+")
        self.mirror = parts[0]
        self.conj = "conj" in parts
        assert self.mirror in MIRRORS
        self.m = nw * ni
        self.succ = {w: tuple(sorted(v for (u, v) in self.R if u == w)) for w in range(nw)}
        self.s = solver if solver is not None else z3.Solver()
        self.track = track
        self.drop = set(drop)          # etiquetas de axiomas que se omiten (ablacion)
        self.labels = {}
        # full = True: P_w se define sobre intensiones completas (todos los pares de W x D) y no
        # sobre sus restricciones a R(w) x D. La codificacion local presupone el lema de localidad,
        # que depende de A2, y la observacion de que G exige reflexividad, que depende de A1 y A2;
        # al retirar A1 o A2 hay que trabajar con intensiones completas. Solo S, G0 y A (F ya es
        # extensional y no usa restricciones).
        self.full = bool(full) and variant != "F"
        # pares (v, y) accesibles desde w, en orden canonico, y su posicion
        if self.full:
            self.rpairs = {w: [(v, y) for v in range(nw) for y in range(ni)] for w in range(nw)}
        else:
            self.rpairs = {w: [(v, y) for v in self.succ[w] for y in range(ni)] for w in range(nw)}
        self.rpos = {w: {p: i for i, p in enumerate(self.rpairs[w])} for w in range(nw)}
        # variables de positividad
        self.P = {}
        for w in range(nw):
            if variant == "F":
                nk = 1 << ni
            else:
                nk = 1 << len(self.rpairs[w])
            self.P[w] = [z3.Bool(f"P_{w}_{k}") for k in range(nk)]
        # existencia
        if quant == "act":
            self.E = {w: [z3.Bool(f"E_{w}_{x}") for x in range(ni)] for w in range(nw)}
            for w in range(nw):
                self._assert("Enonvacio", z3.Or(self.E[w]))
        else:
            self.E = {w: [True] * ni for w in range(nw)}
        self._cache = {}

    # ------------------------------------------------------------------ utilidades
    def _assert(self, label: str, expr):
        if label in self.drop or expr is True:
            return
        if expr is False:
            expr = z3.BoolVal(False)
        if self.track:
            b = self.labels.get(label)
            if b is None:
                b = z3.Bool(f"TRK_{label}")
                self.labels[label] = b
            self.s.add(z3.Implies(b, expr))
        else:
            self.s.add(expr)

    def tracked_literals(self):
        return list(self.labels.values())

    @staticmethod
    def bit(phi: int, w: int, x: int, ni: int) -> bool:
        return bool(phi >> (w * ni + x) & 1)

    def phi_at(self, phi: int, w: int, x: int) -> bool:
        return self.bit(phi, w, x, self.ni)

    def restrict(self, w: int, phi: int) -> int:
        """Indice k de la restriccion de la intension phi a R(w) x D."""
        k = 0
        for i, (v, y) in enumerate(self.rpairs[w]):
            if self.phi_at(phi, v, y):
                k |= 1 << i
        return k

    def kbit(self, w: int, k: int, v: int, y: int) -> bool:
        return bool(k >> self.rpos[w][(v, y)] & 1)

    def all_phi(self):
        return range(1 << self.m)

    def full_mask(self) -> int:
        return (1 << self.m) - 1

    def ext_of(self, X: int, x: int) -> bool:          # extension rigida X en D
        return bool(X >> x & 1)

    # ------------------------------------------------------------------ positividad
    def Pos(self, w: int, phi: int):
        """P_w(phi) para una intension completa phi (o extension X si variant F)."""
        if self.variant == "F":
            return self.P[w][phi & ((1 << self.ni) - 1)]
        return self.P[w][self.restrict(w, phi)]

    def Pos_expr(self, w: int, bits_expr: list):
        """P_w de una propiedad cuya tabla de verdad es una lista de expresiones z3
        (una por par (v, y) de rpairs[w], o por individuo si variant F)."""
        if self.variant == "F":
            n = self.ni
        else:
            n = len(self.rpairs[w])
        terms = []
        for k in range(1 << n):
            eq = []
            for i in range(n):
                b = bool(k >> i & 1)
                e = bits_expr[i]
                if e is True or e is False:
                    if e != b:
                        eq = None
                        break
                else:
                    eq.append(e if b else z3.Not(e))
            if eq is None:
                continue
            terms.append(z3.And(*eq, self.P[w][k]) if eq else self.P[w][k])
        return z3.Or(terms) if terms else z3.BoolVal(False)

    def neg(self, phi: int) -> int:
        return phi ^ self.full_mask()

    # ------------------------------------------------------------------ semantica
    def exists(self, v: int, pred):
        """exists y in E[v]. pred(y)"""
        terms = []
        for y in range(self.ni):
            e, p = self.E[v][y], pred(y)
            if e is False or p is False:
                continue
            if e is True and p is True:
                return True
            terms.append(z3.And(e, p) if e is not True else p)
        return z3.Or(terms) if terms else False

    def forall(self, v: int, pred):
        terms = []
        for y in range(self.ni):
            e, p = self.E[v][y], pred(y)
            if e is False or p is True:
                continue
            if e is True and p is False:
                return False
            terms.append(z3.Implies(e, p) if e is not True else p)
        return z3.And(terms) if terms else True

    @staticmethod
    def And(*xs):
        xs = [x for x in xs if x is not True]
        if any(x is False for x in xs):
            return False
        return z3.And(xs) if xs else True

    @staticmethod
    def Or(*xs):
        xs = [x for x in xs if x is not False]
        if any(x is True for x in xs):
            return True
        return z3.Or(xs) if xs else False

    @staticmethod
    def Not(x):
        if x is True:
            return False
        if x is False:
            return True
        return z3.Not(x)

    @staticmethod
    def Imp(a, b):
        if a is False or b is True:
            return True
        if a is True:
            return b
        if b is False:
            return Encoder.Not(a)
        return z3.Implies(a, b)

    @staticmethod
    def Iff(a, b):
        if a is True:
            return b
        if b is True:
            return a
        if a is False:
            return Encoder.Not(b)
        if b is False:
            return Encoder.Not(a)
        return a == b

    def box(self, w: int, pred_v):
        """nec at w: for all v in R(w). pred_v(v)"""
        return self.And(*[pred_v(v) for v in self.succ[w]])

    def dia(self, w: int, pred_v):
        return self.Or(*[pred_v(v) for v in self.succ[w]])

    # G
    def G(self, w: int, x: int):
        key = ("G", w, x)
        if key in self._cache:
            return self._cache[key]
        if self.variant == "F":
            val = self.And(*[self.Imp(self.P[w][X], self.ext_of(X, x)) for X in range(1 << self.ni)])
        elif self.variant == "A":
            # G x <-> all f (P f <-> nec f x); nec f x depende solo de f|R(w)
            val = self.And(*[self.Iff(self.P[w][k],
                                      all(self.kbit(w, k, v, x) for v in self.succ[w]))
                             for k in range(len(self.P[w]))])
        else:
            if w not in self.succ[w] and not self.full:
                val = False          # ninguna f positiva fija su valor en w (usa A1 y A2)
            else:
                val = self.And(*[self.Imp(self.P[w][k], self.kbit(w, k, w, x))
                                 for k in range(len(self.P[w]))])
        self._cache[key] = val
        return val

    def G_table(self, w: int):
        """Tabla de verdad de G en w sobre rpairs[w] (para P_w(G))."""
        return [self.G(v, y) for (v, y) in self.rpairs[w]]

    def ext_table(self, w: int, prop):
        return [prop(w, y) for y in range(self.ni)]

    # esencia y existencia necesaria, por definicion (sobre todas las intensiones)
    def ess(self, w: int, phi: int, x: int):
        key = ("ess", w, phi, x)
        if key in self._cache:
            return self._cache[key]
        if self.variant == "A":
            # all g: nec g x <-> nec(all y. f y -> g y). Tomando g = haecceidad rigida de x y
            # g = f se obtiene: para todo v en R(w), {y en E[v] : f_v y} = {x}
            val = self.box(w, lambda v: self.And(
                self.E[v][x], self.phi_at(phi, v, x),
                self.forall(v, lambda y: self.Imp(self.phi_at(phi, v, y), y == x))))
        else:
            head = True if self.variant == "G0" else self.phi_at(phi, w, x)
            # all g (g x -> nec(all y. f y -> g y)); la conjuncion sobre todas las g con g x
            # equivale a: para v en R(w), y en E[v]: f_v(y) -> (v,y) = (w,x)
            body = self.box(w, lambda v: self.forall(
                v, lambda y: self.Imp(self.phi_at(phi, v, y), (v, y) == (w, x))))
            val = self.And(head, body)
        self._cache[key] = val
        return val

    def ess_bruteforce(self, w: int, phi: int, x: int):
        """Definicion literal, sin la reduccion de la conjuncion (para E03)."""
        if self.variant == "A":
            terms = []
            for psi in self.all_phi():
                lhs = all(self.phi_at(psi, v, x) for v in self.succ[w])
                rhs = self.box(w, lambda v: self.forall(v, lambda y: self.Imp(self.phi_at(phi, v, y),
                                                                             self.phi_at(psi, v, y))))
                terms.append(self.Iff(lhs, rhs))
            return self.And(*terms)
        head = True if self.variant == "G0" else self.phi_at(phi, w, x)
        terms = []
        for psi in self.all_phi():
            if not self.phi_at(psi, w, x):
                continue
            terms.append(self.box(w, lambda v: self.forall(
                v, lambda y: self.Imp(self.phi_at(phi, v, y), self.phi_at(psi, v, y)))))
        return self.And(head, *terms)

    def NE(self, w: int, x: int, brute: bool = False):
        key = ("NE", w, x, brute)
        if key in self._cache:
            return self._cache[key]
        essf = self.ess_bruteforce if brute else self.ess
        if self.variant == "F":
            terms = []
            for X in range(1 << self.ni):
                e = self.And(self.ext_of(X, x),
                             self.box(w, lambda v: self.forall(
                                 v, lambda y: self.Imp(self.ext_of(X, y), y == x))))
                terms.append(self.Imp(e, self.box(w, lambda v: self.exists(v, lambda y: self.ext_of(X, y)))))
            val = self.And(*terms)
        else:
            terms = []
            for phi in self.all_phi():
                e = essf(w, phi, x)
                if e is False:
                    continue
                terms.append(self.Imp(e, self.box(w, lambda v: self.exists(v, lambda y: self.phi_at(phi, v, y)))))
            val = self.And(*terms)
        self._cache[key] = val
        return val

    # ------------------------------------------------------------------ axiomas
    def add_axioms(self):
        nw, ni = self.nw, self.ni
        V = self.variant
        for w in range(nw):
            P = self.P[w]
            nk = len(P)
            n = ni if V == "F" else len(self.rpairs[w])
            full = (1 << n) - 1
            # A1
            for k in range(nk):
                if V == "A":
                    self._assert("A1", z3.Implies(P[k], z3.Not(P[k ^ full])))
                else:
                    if k < (k ^ full):
                        self._assert("A1", P[k ^ full] == z3.Not(P[k]))
                    elif k == (k ^ full):            # R(w) vacio: la unica intension es a la vez top y bottom
                        self._assert("A1", z3.BoolVal(False))
            # A2 (y A2* en el espejo a): f positiva y f incluida en g sobre R(w) -> g positiva
            if V == "F":
                # extensiones rigidas: nec(all x. X x -> Y x) = para v en R(w), y en E[v]: X y -> Y y
                for k in range(nk):
                    for j in range(nk):
                        if j == k:
                            continue
                        cond = self.box(w, lambda v: self.forall(
                            v, lambda y: self.Imp(self.ext_of(k, y), self.ext_of(j, y))))
                        if cond is False:
                            continue
                        self._assert("A2", self.Imp(self.And(P[k], cond), P[j]))
                        if self.mirror == "a":
                            self._assert("A2s", self.Imp(self.And(P[k ^ full], cond), P[j ^ full]))
            elif self.full:
                # intensiones completas: f incluida en g sobre los pares (v, y) con v en R(w) (e y
                # existente en v, en modo actualista). Equivale a clausura al agregar un par de
                # R(w) x D e invariancia al cambiar el valor en un par fuera de R(w) x D o inexistente.
                for i_p, (v, y) in enumerate(self.rpairs[w]):
                    bit = 1 << i_p
                    dentro = v in self.succ[w]
                    for k in range(nk):
                        if k & bit:
                            continue
                        j = k | bit
                        if not dentro:
                            self._assert("A2", P[k] == P[j])
                            if self.mirror == "a":
                                self._assert("A2s", P[k ^ full] == P[j ^ full])
                            continue
                        if self.quant == "act":
                            self._assert("A2", z3.Implies(z3.Not(self.E[v][y]), P[k] == P[j]))
                        self._assert("A2", z3.Implies(P[k], P[j]))
                        if self.mirror == "a":
                            self._assert("A2s", z3.Implies(P[k ^ full], P[j ^ full]))
            else:
                if self.quant == "act":
                    # actualista: nec(all x. f x -> g x) cuantifica sobre E[v]. A2 equivale a
                    # (i) clausura por supraconjuntos sobre R(w) x D y (ii) invariancia de P al
                    # cambiar el valor de la intension en un par (v, y) con y inexistente en v:
                    # si f esta incluida en g sobre los existentes, g' = g u f difiere de g solo
                    # en pares inexistentes, P(f) -> P(g') por (i) y P(g') <-> P(g) por (ii).
                    for i_p, (v, y) in enumerate(self.rpairs[w]):
                        bit = 1 << i_p
                        ne = z3.Not(self.E[v][y])
                        for k in range(nk):
                            if k & bit:
                                continue
                            self._assert("A2", z3.Implies(ne, P[k] == P[k | bit]))
                # clausura por supraconjuntos: basta agregar un par cada vez (transitividad)
                nbits = len(self.rpairs[w])
                for k in range(nk):
                    for i_p in range(nbits):
                        bit = 1 << i_p
                        if k & bit:
                            continue
                        j = k | bit
                        self._assert("A2", z3.Implies(P[k], P[j]))
                        if self.mirror == "a":
                            # N(k) & k <= j -> N(j), con N(k) = P(~k)
                            self._assert("A2s", z3.Implies(P[k ^ full], P[j ^ full]))
            # A6 conjuncion
            if self.conj:
                for k in range(nk):
                    for j in range(k + 1, nk):
                        self._assert("A6", z3.Implies(z3.And(P[k], P[j]), P[k & j]))
            # A3 / A3*
            if V == "F":
                gt = [self.G(w, y) for y in range(ni)]
            else:
                gt = self.G_table(w)
            if self.mirror == "b":
                self._assert("A3s", self.Pos_expr(w, [self.Not(g) for g in gt]))
            else:
                self._assert("A3", self.Pos_expr(w, gt))
            # A4 (rigidez)
            for v in self.succ[w]:
                for k in range(nk):
                    # P_w(f) -> P_v(f): la misma intension vista desde v
                    if V == "F":
                        self._assert("A4", z3.Implies(P[k], self.P[v][k]))
                    else:
                        # f con restriccion k a R(w); su restriccion a R(v) depende de f fuera
                        # de R(w): la implicacion vale para toda extension, es decir para
                        # cada j sobre rpairs[v] que coincide con k en los pares comunes
                        for j in self._compatible_js(w, k, v):
                            self._assert("A4", z3.Implies(P[k], self.P[v][j]))
                            if V == "A":
                                self._assert("A4b", z3.Implies(z3.Not(P[k]), z3.Not(self.P[v][j])))
            # A5 / A5*
            if V == "F":
                net = [self.NE(w, y) for y in range(ni)]
            else:
                net = [self.NE(v, y) for (v, y) in self.rpairs[w]]
            if self.mirror == "c":
                self._assert("A5s", self.Pos_expr(w, [self.Not(e) for e in net]))
            else:
                self._assert("A5", self.Pos_expr(w, net))

    def _compatible_js(self, w: int, k: int, v: int):
        base = 0
        free_bits = []
        for p, i2 in self.rpos[v].items():
            i = self.rpos[w].get(p)
            if i is None:
                free_bits.append(i2)
            elif k >> i & 1:
                base |= 1 << i2
        for combo in range(1 << len(free_bits)):
            j = base
            for t, b in enumerate(free_bits):
                if combo >> t & 1:
                    j |= 1 << b
            yield j

    def _compatible(self, w: int, k: int, v: int, j: int) -> bool:
        """k (sobre rpairs[w]) y j (sobre rpairs[v]) coinciden en los pares comunes."""
        for p, i in self.rpos[w].items():
            i2 = self.rpos[v].get(p)
            if i2 is not None and (k >> i & 1) != (j >> i2 & 1):
                return False
        return True

    # ------------------------------------------------------------------ enunciados
    def exists_G(self, w: int):
        return self.exists(w, lambda y: self.G(w, y))

    def claim(self, name: str, w: int):
        """Formula del enunciado `name` evaluada en el mundo w."""
        eG = lambda v: self.exists_G(v)
        if name == "P1":      # exists x G x -> nec exists y G y  (forma de sentencia)
            return self.Imp(eG(w), self.box(w, eG))
        if name == "P1x":     # all x in E_w (G x -> nec exists y G y)
            return self.forall(w, lambda x: self.Imp(self.G(w, x), self.box(w, eG)))
        if name == "P1s":     # ~exists x G x -> nec ~exists x G x
            return self.Imp(self.Not(eG(w)), self.box(w, lambda v: self.Not(eG(v))))
        if name == "P2":
            return self.dia(w, eG)
        if name == "P2s":
            return self.dia(w, lambda v: self.Not(eG(v)))
        if name == "C":
            return self.box(w, eG)
        if name == "Cs":
            return self.box(w, lambda v: self.Not(eG(v)))
        if name == "MC":      # colapso modal en w: R(w) incluido en {w}
            return all(v == w for v in self.succ[w])
        if name == "PG":
            gt = [self.G(w, y) for y in range(self.ni)] if self.variant == "F" else self.G_table(w)
            return self.Pos_expr(w, gt)
        if name == "T1":      # P(f) -> dia exists x f x, para toda f
            if self.variant == "F":
                return self.And(*[self.Imp(self.P[w][X], self.dia(w, lambda v: self.exists(v, lambda y: self.ext_of(X, y))))
                                  for X in range(1 << self.ni)])
            return self.And(*[self.Imp(self.P[w][k], self.dia(w, lambda v: self.exists(
                v, lambda y: self.kbit(w, k, v, y)))) for k in range(len(self.P[w]))])
        if name == "T2":      # all x in E_w (G x -> G ess x), con la forma cerrada de la esencia
            if self.variant == "A":
                return self.forall(w, lambda x: self.Imp(self.G(w, x), self.box(w, lambda v: self.And(
                    self.E[v][x], self.G(v, x), self.forall(v, lambda y: self.Imp(self.G(v, y), y == x))))))
            if self.variant == "F":
                return True
            return self.forall(w, lambda x: self.Imp(self.G(w, x), self.And(
                self.G(w, x), self.box(w, lambda v: self.forall(
                    v, lambda y: self.Imp(self.G(v, y), (v, y) == (w, x)))))))
        if name == "PRIN":    # P_w es principal: existe un par (v,y) de rpairs[w] con P_w(k) <-> bit
            n = self.ni if self.variant == "F" else len(self.rpairs[w])
            return self.Or(*[self.And(*[self.Iff(self.P[w][k], bool(k >> i & 1))
                                        for k in range(1 << n)]) for i in range(n)])
        if name == "NEform":  # NE_w(x) <-> R(w) incluido en {w} (posibilista)
            rw = all(v == w for v in self.succ[w])
            return self.And(*[self.Iff(self.NE(w, x), rw) for x in range(self.ni)])
        raise ValueError(name)

    def claim_everywhere(self, name: str):
        return self.And(*[self.claim(name, w) for w in range(self.nw)])

    # ------------------------------------------------------------------ lectura
    def model_dict(self, mdl: z3.ModelRef) -> dict:
        def val(e):
            if e is True or e is False:
                return bool(e)
            r = mdl.eval(e, model_completion=True)
            return z3.is_true(r)
        out = {"nw": self.nw, "ni": self.ni, "R": sorted(self.R), "variant": self.variant,
               "quant": self.quant, "mirror": self.mirror + ("+conj" if self.conj else "")}
        out["E"] = {w: [y for y in range(self.ni) if val(self.E[w][y])] for w in range(self.nw)}
        out["G"] = {w: [y for y in range(self.ni) if val(self.G(w, y))] for w in range(self.nw)}
        out["NE"] = {w: [y for y in range(self.ni) if val(self.NE(w, y))] for w in range(self.nw)}
        pos = {}
        for w in range(self.nw):
            pos[w] = [k for k in range(len(self.P[w])) if val(self.P[w][k])]
        out["P_indices"] = pos
        out["rpairs"] = {w: self.rpairs[w] for w in range(self.nw)}
        out["P_principal"] = {w: self.principal_witness(w, pos[w]) for w in range(self.nw)}
        return out

    def principal_witness(self, w: int, pos_k: list):
        """Si P_w(k) <-> bit i de k para algun i, devuelve el par (v, y); si no, None."""
        n = self.ni if self.variant == "F" else len(self.rpairs[w])
        S = set(pos_k)
        for i in range(n):
            if S == {k for k in range(1 << n) if k >> i & 1}:
                return (i,) if self.variant == "F" else self.rpairs[w][i]
        return None


# ----------------------------------------------------------------------------- consultas
def satisfiable(nw, ni, R, variant, quant, mirror, extra=None, timeout_ms=0, drop=()):
    """SAT de la teoria sobre el marco R; `extra(enc)` agrega formulas (p. ej. ~claim)."""
    s = z3.Solver()
    if timeout_ms:
        s.set("timeout", timeout_ms)
    enc = Encoder(nw, ni, R, variant, quant, mirror, solver=s, drop=drop)
    enc.add_axioms()
    if extra is not None:
        e = extra(enc)
        if e is False:
            return "unsat", None, enc
        if e is not True:
            s.add(e)
    r = s.check()
    if r == z3.sat:
        return "sat", enc.model_dict(s.model()), enc
    if r == z3.unsat:
        return "unsat", None, enc
    return "unknown", None, enc


def unsat_core(nw, ni, R, variant, quant, mirror, extra=None, drop=()):
    """Nucleo insatisfacible en terminos de etiquetas de axiomas (A1, A2, A3, A4, A5...)."""
    s = z3.Solver()
    enc = Encoder(nw, ni, R, variant, quant, mirror, solver=s, track=True, drop=drop)
    enc.add_axioms()
    if extra is not None:
        e = extra(enc)
        if e is False:
            return "unsat", []
        if e is not True:
            s.add(e)
    r = s.check(enc.tracked_literals())
    if r == z3.unsat:
        core = s.unsat_core()
        names = sorted({str(c)[4:] for c in core})
        return "unsat", names
    return str(r), None


def frame_report(nw, ni, R, variant, quant, mirror, claims, drop=(), timeout_ms=0, full=False):
    """Codifica la teoria una sola vez sobre el marco R y decide, con push/pop, la
    consistencia y cada enunciado en cada mundo. Devuelve
    {"sat": bool, "cm": {claim: (w, modelo)}, "unknown": [claims]}; un claim ausente de
    "cm" y de "unknown" no tiene contramodelo en este marco."""
    s = z3.Solver()
    if timeout_ms:
        s.set("timeout", timeout_ms)
    enc = Encoder(nw, ni, R, variant, quant, mirror, solver=s, drop=drop, full=full)
    enc.add_axioms()
    out = {"sat": False, "cm": {}, "unknown": []}
    r = s.check()
    if r != z3.sat:
        if r != z3.unsat:
            out["unknown"] = list(claims)
        return out
    out["sat"] = True
    for c in claims:
        for w in range(nw):
            e = enc.Not(enc.claim(c, w))
            if e is False:
                continue
            s.push()
            if e is not True:
                s.add(e)
            r = s.check()
            if r == z3.sat:
                out["cm"][c] = (w, enc.model_dict(s.model()))
                s.pop()
                break
            if r != z3.unsat and c not in out["unknown"]:
                out["unknown"].append(c)
            s.pop()
    return out


def consistent_in_class(nw, ni, cls, variant, quant, mirror, timeout_ms=0, drop=(), frame_list=None):
    """Primer marco de la clase donde la teoria tiene modelo, o None."""
    for R in (frame_list if frame_list is not None else frames(nw, cls)):
        st, mdl, _ = satisfiable(nw, ni, R, variant, quant, mirror, timeout_ms=timeout_ms, drop=drop)
        if st == "sat":
            return R, mdl
    return None, None


def valid_in_class(nw, ni, cls, variant, quant, mirror, claim, timeout_ms=0, drop=(), frame_list=None,
                   full=False):
    """`claim` vale en todo mundo de todo modelo de tamano (nw, ni) en la clase?
    Devuelve ("valid", None) o ("countermodel", (R, w, modelo)) o ("unknown", None).
    La teoria se codifica una vez por marco; cada mundo se decide con push/pop."""
    unknown = False
    for R in (frame_list if frame_list is not None else frames(nw, cls)):
        rep = frame_report(nw, ni, R, variant, quant, mirror, (claim,), drop=drop, timeout_ms=timeout_ms,
                           full=full)
        if claim in rep["cm"]:
            w, mdl = rep["cm"][claim]
            return "countermodel", (sorted(R), w, mdl)
        if rep["unknown"]:
            unknown = True
    return ("unknown" if unknown else "valid"), None


def blocks(fr: list, nw: int, ni: int) -> list:
    """Parte una lista de marcos en bloques de costo parecido para repartirlos en el pool:
    un marco por bloque con dominios de 12 pares, 8 con dominios de 8 a 11, 64 en el resto."""
    por_bloque = 1 if nw * ni >= 12 else (8 if nw * ni >= 8 else 64)
    return [fr[i:i + por_bloque] for i in range(0, len(fr), por_bloque)] or [[]]


# ----------------------------------------------------------------------------- tamanos
def size_grid(mode: str, cls: str = "K") -> list:
    """Tamanos (nw, ni) que recorre cada experimento segun el modo.

    pilot: cabe en menos de 2 minutos por experimento en CPU.
    full : el presupuesto es un fin de semana en 64 nucleos. La clase K con nw = 4
           tiene 3044 marcos no isomorfos y nw = 5 tiene 291 968, por eso K se corta
           en nw = 4. El tamano (4, 3) cuesta cerca de 100 s por marco denso en S
           (medido en la prueba piloto) y se reserva a KB y S5, que tienen 90 y 15
           marcos. KT y S4 llegan a nw = 5 con ni = 1 y a nw = 4 con ni = 2.
    """
    if mode == "pilot":
        return [(1, 1), (1, 2), (1, 3), (2, 1), (2, 2)]
    grid = [(1, 1), (1, 2), (1, 3), (1, 4), (2, 1), (2, 2), (2, 3), (3, 1), (3, 2), (3, 3), (4, 1), (4, 2)]
    if cls in ("KB", "S5"):
        grid += [(4, 3), (5, 1), (5, 2)]
    elif cls in ("KT", "S4"):
        grid += [(5, 1)]
    return grid


def frame_chunks(nw: int, cls: str, n_chunks: int) -> list:
    fr = list(frames(nw, cls))
    n_chunks = max(1, min(n_chunks, len(fr)))
    return [fr[i::n_chunks] for i in range(n_chunks)]


def model_summary(mdl: dict) -> str:
    if mdl is None:
        return "-"
    R = ";".join(f"{w}>{v}" for (w, v) in mdl["R"])
    G = ";".join(f"{w}:{''.join(map(str, ys))}" for w, ys in mdl["G"].items())
    return f"R[{R}] G[{G}]"


def run_pool(ctx, fn, tareas: list, msg: str = "") -> list:
    """Ejecuta fn(tarea) en un pool de procesos con barra de progreso.

    Si el lanzador corta por calibracion (CalibrationStop), cancela lo pendiente y
    no espera a que terminen las tareas en curso.
    """
    from concurrent.futures import ProcessPoolExecutor, as_completed
    from common.context import CalibrationStop
    out = []
    n = len(tareas)
    if getattr(ctx, "_calib", 0) > 0:
        # calibracion: orden aleatorio reproducible, para que las primeras tareas terminadas
        # representen el costo medio y no el de las mas grandes
        import random
        tareas = list(tareas)
        random.Random(12345).shuffle(tareas)
    procesos = ctx.pool_workers(n)
    pool = ProcessPoolExecutor(max_workers=procesos)
    try:
        futs = [pool.submit(fn, t) for t in tareas]
        ctx.progress(0, n, msg or f"{procesos} procesos")
        for k, f in enumerate(as_completed(futs), 1):
            out.append(f.result())
            ctx.progress(k, n, msg or f"{procesos} procesos")
    except BaseException:
        # corte por calibracion o por error: los procesos del pool siguen calculando tareas que
        # en modo full duran horas, y el interprete espera a que terminen antes de salir. Se
        # cancelan las pendientes y se terminan los procesos en curso.
        procs = list(getattr(pool, "_processes", {}).values())
        pool.shutdown(wait=False, cancel_futures=True)
        for p in procs:
            try:
                p.kill()
            except Exception:
                pass
        raise
    pool.shutdown(wait=True)
    return out
