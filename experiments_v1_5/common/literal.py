"""Semantica literal por fuerza bruta, independiente de homl.py.

Implementa la Definicion 3.1 del articulo sin ninguna reduccion: las intensiones son
conjuntos de pares (mundo, individuo), P_w es un conjunto de intensiones, y D1, D2, D3,
D1A, D2A y los axiomas se evaluan tal como estan escritos, con los cuantificadores de
propiedades sobre todas las intensiones. No usa localidad ni formas cerradas, por lo que
sirve para contrastar el codificador SMT tambien cuando se retira A1 o A2.

Solo es practicable con pocos pares mundo-individuo: con n pares hay 2^n intensiones y
2^(2^n) familias candidatas por mundo.
"""
from __future__ import annotations
import itertools


class Sem:
    def __init__(self, nw, ni, R, variant="S", quant="pos", mirror="none", drop=()):
        assert variant in ("S", "A")
        self.nw, self.ni, self.R = nw, ni, frozenset(R)
        self.V, self.q, self.mir, self.drop = variant, quant, mirror, set(drop)
        self.W, self.D = range(nw), range(ni)
        self.succ = {w: sorted(v for (a, v) in self.R if a == w) for w in self.W}
        self.pairs = [(v, y) for v in self.W for y in self.D]
        n = len(self.pairs)
        self.props = [frozenset(p for i, p in enumerate(self.pairs) if m >> i & 1) for m in range(1 << n)]
        self.all = frozenset(self.pairs)

    def neg(self, phi):
        return self.all - phi

    def ex(self, v, pred): return any(pred(y) for y in self.E[v])
    def all_(self, v, pred): return all(pred(y) for y in self.E[v])
    def box(self, w, pred): return all(pred(v) for v in self.succ[w])

    def nec_incl(self, w, phi, psi):
        return self.box(w, lambda v: self.all_(v, lambda y: ((v, y) not in phi) or ((v, y) in psi)))

    # definiciones literales
    def G(self, w, x):
        if self.V == "A":
            return all((phi in self.P[w]) == self.box(w, lambda v: (v, x) in phi) for phi in self.props)
        return all((w, x) in phi for phi in self.P[w])

    def ess(self, w, phi, x):
        if self.V == "A":
            return all(self.box(w, lambda v: (v, x) in psi) == self.nec_incl(w, phi, psi) for psi in self.props)
        return (w, x) in phi and all(((w, x) not in psi) or self.nec_incl(w, phi, psi) for psi in self.props)

    def NE(self, w, x):
        return all((not self.ess(w, phi, x)) or self.box(w, lambda v: self.ex(v, lambda y: (v, y) in phi))
                   for phi in self.props)

    def Gprop(self): return frozenset((v, y) for (v, y) in self.pairs if self.G(v, y))

    def NEprop(self):
        # NE no depende de P (D2, D2A y D3 no lo mencionan): se calcula una vez por asignacion
        # de existencia, con la definicion literal, y se reutiliza para todas las familias P
        key = tuple(sorted(self.E.items()))
        cache = self.__dict__.setdefault("_ne_cache", {})
        if key not in cache:
            cache[key] = frozenset((v, y) for (v, y) in self.pairs if self.NE(v, y))
        return cache[key]

    # axiomas que solo miran P_w
    def local_ok(self, w, Pw):
        props = self.props
        if "A1" not in self.drop:
            if self.V == "A":
                if any(phi in Pw and self.neg(phi) in Pw for phi in props): return False
            elif any((phi in Pw) == (self.neg(phi) in Pw) for phi in props): return False
        if "A2" not in self.drop:
            for phi in Pw:
                for psi in props:
                    if psi not in Pw and self.nec_incl(w, phi, psi): return False
        if self.mir == "a":
            for phi in props:
                if self.neg(phi) in Pw:
                    for psi in props:
                        if self.neg(psi) not in Pw and self.nec_incl(w, phi, psi): return False
        return True

    def global_ok(self):
        Gp = self.Gprop()
        for w in self.W:
            Pw = self.P[w]
            if self.mir == "b":
                if self.neg(Gp) not in Pw: return False
            elif "A3" not in self.drop and Gp not in Pw: return False
            for v in self.succ[w]:
                Pv = self.P[v]
                if "A4" not in self.drop and not Pw <= Pv: return False
                if self.V == "A" and "A4b" not in self.drop and not Pv <= Pw: return False
        if "A5" not in self.drop or self.mir == "c":
            NEp = self.NEprop()
            for w in self.W:
                if self.mir == "c":
                    if self.neg(NEp) not in self.P[w]: return False
                elif NEp not in self.P[w]: return False
        return True

    def existence_sets(self):
        if self.q == "pos":
            return [tuple(tuple(self.D) for _ in self.W)]
        opts = [c for r in range(1, self.ni + 1) for c in itertools.combinations(self.D, r)]
        return list(itertools.product(opts, repeat=self.nw))

    def models(self):
        """Genera todos los modelos (E, P) de la teoria sobre el marco."""
        nprops = len(self.props)
        for E in self.existence_sets():
            self.E = {w: E[w] for w in self.W}
            cands = []
            for w in self.W:
                cw = []
                for m in range(1 << nprops):
                    Pw = frozenset(self.props[i] for i in range(nprops) if m >> i & 1)
                    if self.local_ok(w, Pw):
                        cw.append(Pw)
                if not cw:
                    break
                cands.append(cw)
            else:
                for P in itertools.product(*cands):
                    self.P = {w: P[w] for w in self.W}
                    if self.global_ok():
                        yield self.E, self.P

    def exG(self, w): return self.ex(w, lambda y: self.G(w, y))

    def claim(self, name, w):
        if name == "P1": return (not self.exG(w)) or self.box(w, self.exG)
        if name == "P1s": return self.exG(w) or self.box(w, lambda v: not self.exG(v))
        if name == "C": return self.box(w, self.exG)
        if name == "Cs": return self.box(w, lambda v: not self.exG(v))
        if name == "MC": return set(self.succ[w]) <= {w}
        raise ValueError(name)

    def falsifiable(self, claims):
        """{(claim, w): True si algun modelo falsa el enunciado en w}, y si la teoria tiene modelo."""
        out = {(c, w): False for c in claims for w in self.W}
        sat = False
        for _ in self.models():
            sat = True
            for c in claims:
                for w in self.W:
                    if not out[(c, w)] and not self.claim(c, w):
                        out[(c, w)] = True
        return sat, out


def labelled_frames(nw):
    pairs = [(a, b) for a in range(nw) for b in range(nw)]
    for m in range(1 << len(pairs)):
        yield frozenset(p for i, p in enumerate(pairs) if m >> i & 1)
