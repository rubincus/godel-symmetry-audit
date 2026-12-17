"""Contexto que recibe cada experimento: dispositivo, hilos, modo, salida,
barra de progreso y registro de verificaciones de cierre."""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path


class CalibrationStop(Exception):
    """Corta el experimento cuando la calibracion de tiempo ya midio lo necesario."""


def emit(tag: str, payload) -> None:
    sys.stdout.write(f"@@{tag} {json.dumps(payload, ensure_ascii=False, default=str)}\n")
    sys.stdout.flush()


class Context:
    def __init__(self, exp_id, device, threads, mode, outdir, seed, calib_seconds=0.0,
                 device_label=None, vram_gb=0.0):
        self.exp_id = exp_id
        self.device = device                # "cpu" o "cuda:0" (el proceso ve una sola GPU)
        self.device_label = device_label or device   # GPU fisica segun nvidia-smi
        self.vram_gb = float(vram_gb)       # VRAM total de la GPU asignada (0 en CPU)
        self.threads = int(threads)         # hilos o procesos de CPU asignados
        self.mode = mode                    # "pilot" o "full"
        self.outdir = Path(outdir)
        self.seed = int(seed)
        self.checks = []
        self._calib = float(calib_seconds)
        self._t0 = time.perf_counter()
        self._t_first = None
        self._k_first = 0
        self._last_emit = 0.0
        self._k_last, self._n_last = 0, 0
        self.outdir.mkdir(parents=True, exist_ok=True)
        if self._calib > 0:
            self._vigilante()

    def _vigilante(self) -> None:
        """La calibracion se corta en ctx.progress. Si el experimento pasa mucho tiempo sin
        informar progreso (preparacion larga, tareas de horas), este hilo cierra la medicion
        con lo que haya y termina el proceso, para que el lanzador no quede esperando."""
        import os, sys, threading
        tope = max(60.0, 10.0 * self._calib)

        def corta():
            t = time.perf_counter()
            if self._t_first is not None and self._k_last > self._k_first:
                emit("CALIB", {"setup_s": self._t_first - self._t0, "loop_s": t - self._t_first,
                               "k0": self._k_first, "k": self._k_last, "n": self._n_last})
            else:
                # sin unidades terminadas: se informa una cota inferior (una unidad de n en `tope` s)
                emit("CALIB", {"setup_s": 0.0, "loop_s": t - self._t0, "k0": 0, "k": 1,
                               "n": max(1, self._n_last), "cota_inferior": True})
            sys.stdout.flush()
            os._exit(0)

        h = threading.Timer(tope, corta)
        h.daemon = True
        h.start()

    # ------------------------------------------------------------ utilidades
    @property
    def on_gpu(self) -> bool:
        return self.device.startswith("cuda")

    def pick(self, pilot, full):
        """Devuelve el tamano de problema segun el modo."""
        return pilot if self.mode == "pilot" else full

    def log(self, msg: str) -> None:
        print(f"[{self.exp_id}] {msg}", flush=True)

    def torch_device(self, tf32: bool = False, determinista: bool = False):
        """Dispositivo torch preparado por gpu_turbo.preparar().

        tf32=False (por defecto): precision completa en float32, para verificar
        enunciados. tf32=True: TF32 en matmul y cuDNN, para entrenar redes mas rapido.
        """
        import torch
        torch.manual_seed(self.seed)
        torch.set_num_threads(max(1, self.threads))
        if not self.on_gpu:
            return torch.device("cpu")
        try:
            import gpu_turbo
            dev = gpu_turbo.preparar(gpu=0, determinista=determinista)
        except Exception as exc:
            self.log(f"gpu_turbo.preparar no disponible ({exc}); se usa configuracion basica")
            dev = torch.device(self.device)
        torch.set_float32_matmul_precision("high" if tf32 else "highest")
        torch.backends.cuda.matmul.allow_tf32 = bool(tf32)
        torch.backends.cudnn.allow_tf32 = bool(tf32)
        return dev

    def pool_workers(self, n_tareas: int | None = None) -> int:
        """Procesos para ProcessPoolExecutor. Windows admite 61 como maximo."""
        import os
        tope = 61 if os.name == "nt" else self.threads
        n = max(1, min(self.threads, tope))
        return min(n, n_tareas) if n_tareas else n

    def rng(self):
        import numpy as np
        return np.random.default_rng(self.seed)

    # -------------------------------------------------------------- progreso
    def progress(self, k: int, n: int, msg: str = "") -> None:
        """Informa k de n unidades de trabajo del experimento completo.

        Usa una sola cuenta global por experimento: el lanzador extrapola el
        tiempo total a partir de las primeras unidades.
        """
        now = time.perf_counter()
        self._k_last, self._n_last = k, n
        if self._t_first is None:
            self._t_first, self._k_first = now, k
        if self._calib > 0 and k > self._k_first and (now - self._t_first) >= self._calib:
            emit("CALIB", {"setup_s": self._t_first - self._t0, "loop_s": now - self._t_first,
                           "k0": self._k_first, "k": k, "n": n})
            raise CalibrationStop()
        if k >= n or now - self._last_emit >= 0.2:
            self._last_emit = now
            emit("PROGRESS", {"k": k, "n": n, "msg": msg})

    # ---------------------------------------------------------------- cierre
    def check(self, claim_id: str, descripcion: str, valor, tolerancia, op: str = "<=",
              tipo: str = "aproximacion") -> bool:
        """Registra una verificacion contra una tolerancia declarada de antemano.

        claim_id : identificador del enunciado en closure_matrix.csv (A1, L2, T1, E7...)
        op       : "<=", ">=", "==" (con tolerancia absoluta), "in" (tolerancia = [a, b])
        tipo     : ejemplo | contraejemplo | aproximacion | modelacion
        En un contraejemplo la verificacion pasa cuando la violacion esperada se observa.
        """
        v = float(valor)
        if op == "<=":
            ok = v <= float(tolerancia)
        elif op == ">=":
            ok = v >= float(tolerancia)
        elif op == "in":
            ok = float(tolerancia[0]) <= v <= float(tolerancia[1])
        elif op == "==":
            ok = abs(v) <= float(tolerancia)
        else:
            raise ValueError(f"operador no soportado: {op}")
        ok = bool(ok and math.isfinite(v))
        self.checks.append({"claim_id": claim_id, "descripcion": descripcion, "valor": v,
                            "op": op, "tolerancia": tolerancia, "tipo": tipo, "cumple": ok})
        self.log(f"check {claim_id}: {descripcion} -> {v:.6g} {op} {tolerancia} : "
                 f"{'CUMPLE' if ok else 'NO CUMPLE'}")
        return ok

    # --------------------------------------------------------------- guardar
    def save_json(self, name: str, obj) -> Path:
        path = self.outdir / name
        path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str),
                        encoding="utf-8")
        return path

    def save_csv(self, name: str, header, rows) -> Path:
        import csv
        path = self.outdir / name
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(header)
            w.writerows(rows)
        return path

    def savefig(self, fig, name: str) -> None:
        """Guarda la figura en PNG (300 dpi) y PDF vectorial."""
        fig.savefig(self.outdir / f"{name}.png", dpi=300, bbox_inches="tight")
        fig.savefig(self.outdir / f"{name}.pdf", bbox_inches="tight")
