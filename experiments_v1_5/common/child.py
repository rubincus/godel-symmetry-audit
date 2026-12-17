"""Ejecuta un experimento en un proceso aislado.

El lanzador llama:  python -u -m common.child --exp E01_nombre --device cuda:0 ...
Un fallo o un agotamiento de memoria queda confinado a este proceso.
"""
from __future__ import annotations

import argparse
import importlib
import os
import sys
import time
import traceback


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", required=True)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--device-label", default="")     # GPU fisica (el hijo ve solo cuda:0)
    ap.add_argument("--vram-gb", type=float, default=0.0)
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--mode", default="pilot")
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--seed", type=int, default=20261213)
    ap.add_argument("--calib-seconds", type=float, default=0.0)
    a = ap.parse_args()

    for var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                "NUMEXPR_NUM_THREADS"):
        os.environ[var] = str(max(1, a.threads))
    os.environ.setdefault("MPLBACKEND", "Agg")

    from common.context import CalibrationStop, Context, emit
    ctx = Context(a.exp, a.device, a.threads, a.mode, a.outdir, a.seed, a.calib_seconds,
                  device_label=a.device_label or a.device, vram_gb=a.vram_gb)
    t0 = time.perf_counter()
    result = {"exp": a.exp, "device": ctx.device_label, "threads": a.threads, "mode": a.mode,
              "seed": a.seed, "estado": "ERROR", "metricas": {}, "checks": []}
    try:
        mod = importlib.import_module(f"experiments.{a.exp}")
        result["meta"] = getattr(mod, "META", {})
        metricas = mod.run(ctx) or {}
        dt = time.perf_counter() - t0
        if a.calib_seconds > 0:        # termino antes de agotar la ventana de calibracion
            emit("CALIB", {"setup_s": 0.0, "loop_s": dt, "k0": 0, "k": 1, "n": 1})
            return 0
        result["metricas"] = metricas
        result["checks"] = ctx.checks
        if not ctx.checks:
            result["estado"] = "SIN_CRITERIO"
        elif all(c["cumple"] for c in ctx.checks):
            result["estado"] = "CIERRA"
        else:
            result["estado"] = "NO_CIERRA"
    except CalibrationStop:
        # salida inmediata: no se espera a hilos ni procesos auxiliares del experimento
        sys.stdout.flush()
        os._exit(0)
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["traceback"] = traceback.format_exc()
        print(result["traceback"], flush=True)
    result["tiempo_s"] = round(time.perf_counter() - t0, 3)
    if a.device.startswith("cuda"):
        try:
            import torch
            idx = int(a.device.split(":")[1])
            result["vram_pico_gb"] = round(torch.cuda.max_memory_allocated(idx) / 2**30, 3)
        except Exception:
            pass
    if a.calib_seconds <= 0:
        ctx.save_json("metrics.json", result)
    emit("RESULT", result)
    return 0 if result["estado"] != "ERROR" else 1


if __name__ == "__main__":
    sys.exit(main())
