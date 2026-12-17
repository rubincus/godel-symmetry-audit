#!/usr/bin/env python
"""Lanzador del pack de experimentos computacionales.

    python EJECUTAR_TODO.py                      menu interactivo
    python EJECUTAR_TODO.py --mode pilot         corrida corta de comprobacion
    python EJECUTAR_TODO.py --device hybrid --mode full --yes
    python EJECUTAR_TODO.py --check-only         solo verifica software y hardware

Pasos: (0) gpu_turbo.py parte primero: inventario de GPU, variables CUDA y revision
del sistema, (1) verifica software y hardware, (2) permite elegir CPU, una GPU, las
dos GPU o el modo hibrido, (3) calibra y estima el tiempo de cada configuracion,
(4) ejecuta cada experimento en un proceso aislado, con una sola GPU visible por
proceso, barras de progreso y monitoreo de uso, memoria y temperatura, y
(5) guarda todo en Results_of_Modelation, junto al ZIP del pack.
"""
from __future__ import annotations

import argparse
import ast
import csv
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

RESULTS_NAME = "Results_of_Modelation"
CALIB_SECONDS = 8.0            # ventana de medicion por experimento y dispositivo
MAX_FILE_MB_IN_ZIP = 50        # archivos mayores quedan fuera del ZIP para subir
DEVICE_CHOICES = ["ask", "auto", "cpu", "gpu0", "gpu1", "multi", "hybrid"]


# --------------------------------------------------------------------- entorno
def reexec_in_venv() -> None:
    """Si existe .venv en el pack y no es el interprete activo, relanza con el."""
    exe = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if exe.exists() and Path(sys.prefix).resolve() != (ROOT / ".venv").resolve() \
            and os.environ.get("PACK_NO_REEXEC") != "1":
        env = dict(os.environ, PACK_NO_REEXEC="1")
        sys.exit(subprocess.call([str(exe), str(Path(__file__).resolve())] + sys.argv[1:], env=env))


def results_base(user_dir: str | None) -> Path:
    """Results_of_Modelation va en la carpeta donde se guardo y descomprimio el ZIP."""
    if user_dir:
        return Path(user_dir).expanduser().resolve()
    p1, p2 = ROOT.parent, ROOT.parent.parent
    if any(p1.glob("*.zip")):
        return p1 / RESULTS_NAME
    if p1.name == ROOT.name and any(p2.glob("*.zip")):     # doble anidado de "Extraer todo"
        return p2 / RESULTS_NAME
    return p1 / RESULTS_NAME


def discover() -> list:
    """Lee META de cada experiments/Exx_*.py sin importar el modulo."""
    exps = []
    for path in sorted((ROOT / "experiments").glob("E[0-9][0-9]_*.py")):
        meta = {}
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "META":
                meta = ast.literal_eval(node.value)
        meta.setdefault("id", path.stem[:3])
        meta.setdefault("titulo", path.stem)
        meta.setdefault("prefiere", "any")
        meta.setdefault("claims", [])
        meta["modulo"] = path.stem
        exps.append(meta)
    return exps


# ----------------------------------------------------------------------- barras
try:
    from tqdm import tqdm
except ImportError:                                   # barra minima si falta tqdm
    class tqdm:                                       # noqa: N801
        _lock = threading.Lock()

        def __init__(self, total=1, desc="", position=0, **_):
            self.total, self.desc, self.n, self._t = total, desc, 0, 0.0

        def update(self, d=1):
            self.n += d
            self._show()

        def reset(self, total=None):
            self.total, self.n = total or self.total, 0

        def set_description_str(self, d):
            self.desc = d

        def set_postfix_str(self, *_a, **_k):
            pass

        def refresh(self):
            pass

        def _show(self, force=False):
            if force or time.time() - self._t > 5:
                self._t = time.time()
                pct = 100 * self.n / max(self.total, 1e-9)
                with tqdm._lock:
                    print(f"  [{'#' * int(pct // 5):<20}] {pct:5.1f} %  {self.desc}", flush=True)

        def close(self):
            self._show(force=True)


def fmt_time(s: float) -> str:
    s = int(round(s))
    if s < 60:
        return f"{s} s"
    if s < 3600:
        return f"{s // 60} min {s % 60:02d} s"
    return f"{s // 3600} h {s % 3600 // 60:02d} min"


# --------------------------------------------------------------- proceso hijo
def run_child(exp, device, threads, mode, outdir, seed, calib=0.0, on_progress=None, log=None,
              vram_gb=0.0):
    """Cada hijo ve una sola GPU (CUDA_VISIBLE_DEVICES) y la usa como cuda:0."""
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", PYTHONPATH=str(ROOT),
               CUDA_DEVICE_ORDER="PCI_BUS_ID")
    interno = device
    if device.startswith("cuda"):
        env["CUDA_VISIBLE_DEVICES"] = device.split(":")[1]
        interno = "cuda:0"
    cmd = [sys.executable, "-u", "-m", "common.child", "--exp", exp["modulo"],
           "--device", interno, "--device-label", device, "--vram-gb", str(vram_gb),
           "--threads", str(threads), "--mode", mode,
           "--outdir", str(outdir), "--seed", str(seed), "--calib-seconds", str(calib)]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", cwd=ROOT, env=env)
    out = {"result": None, "calib": None, "tail": []}
    for line in proc.stdout:
        line = line.rstrip("\n")
        if line.startswith("@@PROGRESS "):
            if on_progress:
                on_progress(json.loads(line[11:]))
        elif line.startswith("@@RESULT "):
            out["result"] = json.loads(line[9:])
        elif line.startswith("@@CALIB "):
            out["calib"] = json.loads(line[8:])
        else:
            out["tail"] = (out["tail"] + [line])[-40:]
            if log:
                log.write(line + "\n")
                log.flush()
    out["returncode"] = proc.wait()
    return out


# ------------------------------------------------------------- configuracion
def build_slots(config: str, workers: int, gpus: list, info: dict | None = None) -> list:
    """Cada ranura ejecuta un experimento a la vez en su dispositivo.

    gpus llega ordenado de mayor a menor VRAM: la primera ranura GPU es la mas
    grande y toma primero, asi recibe los experimentos mas pesados.
    """
    info = info or {}

    def gpu_slot(g, hilos):
        d = info.get(str(g), {})
        return {"device": f"cuda:{g}", "kind": "gpu", "threads": hilos,
                "vram_gb": d.get("vram_gb", 0), "nombre": d.get("nombre", f"GPU {g}")}

    if config == "cpu":
        return [{"device": "cpu", "kind": "cpu", "threads": workers, "vram_gb": 0}]
    if config in ("gpu0", "gpu1"):
        return [gpu_slot(int(config[-1]), workers)]
    if config == "multi":
        return [gpu_slot(g, max(1, workers // len(gpus))) for g in gpus]
    if config == "hybrid":
        por_gpu = max(1, min(8, workers // (2 * len(gpus))))   # hilos que alimentan cada GPU
        slots = [gpu_slot(g, por_gpu) for g in gpus]
        slots.append({"device": "cpu", "kind": "cpu", "vram_gb": 0,
                      "threads": max(1, workers - por_gpu * len(gpus))})
        return slots
    raise ValueError(config)


def available_configs(gpus: list, info: dict | None = None) -> list:
    info = info or {}

    def nom(g):
        d = info.get(str(g), {})
        return f"GPU {g} ({d.get('nombre', '?')}, {d.get('vram_gb', '?')} GB)"

    cfgs = [("cpu", "Solo CPU")]
    for g in sorted(gpus):
        if g in (0, 1):
            cfgs.append((f"gpu{g}", f"Solo {nom(g)}"))
    if len(gpus) >= 2:
        cfgs.append(("multi", f"Las {len(gpus)} GPU en paralelo, lo mas pesado a la mayor"))
    if gpus:
        cfgs.append(("hybrid", "Hibrido: GPU para lo tensorial y CPU para los barridos"))
    return cfgs


def eligible(exp, slot, hybrid: bool) -> bool:
    """Respeta la VRAM minima declarada en META y, en hibrido, la preferencia."""
    if slot["kind"] == "gpu" and slot.get("vram_gb") and \
            float(exp.get("vram_gb", 0) or 0) > float(slot["vram_gb"]):
        return False
    if not hybrid:
        return True
    pref = exp["prefiere"]
    return pref == "any" or pref == slot["kind"]


def por_peso(exps, est) -> list:
    """Los experimentos mas largos primero: van a la ranura que parte antes (la GPU mayor)."""
    def costo(e):
        vals = [v for v in est.get(e["id"], {}).values() if v]
        return max(vals) if vals else 0.0
    return sorted(exps, key=lambda e: (-costo(e), e["id"]))


def simulate(exps, slots, est, hybrid) -> float:
    """Tiempo de pared estimado con la misma regla de reparto que la ejecucion."""
    libre = {i: 0.0 for i in range(len(slots))}
    fin, pend = 0.0, por_peso(exps, est)
    while pend and libre:
        i = min(libre, key=libre.get)
        cand = [e for e in pend if eligible(e, slots[i], hybrid)]
        if not cand:                    # esta ranura ya no tiene trabajo compatible
            del libre[i]
            continue
        pend.remove(cand[0])
        libre[i] += est[cand[0]["id"]].get(slots[i]["kind"]) or 0.0
        fin = max(fin, libre[i])
    return fin


def calibrate(exps, kinds, workers, gpus, mode, seed, info=None) -> dict:
    """Corre unos segundos de cada experimento y extrapola su duracion."""
    est = {e["id"]: {} for e in exps}
    trabajos = [(e, k) for e in exps for k in kinds]
    barra = tqdm(total=len(trabajos), desc="Calibrando tiempos", position=0, leave=True,
                 dynamic_ncols=True)
    for e, kind in trabajos:
        device = "cpu" if kind == "cpu" else f"cuda:{gpus[0]}"
        with tempfile.TemporaryDirectory() as tmp:
            out = run_child(e, device, workers, mode, tmp, seed, calib=CALIB_SECONDS,
                            vram_gb=(info or {}).get(str(gpus[0]), {}).get("vram_gb", 0)
                            if kind == "gpu" else 0)
        c = out["calib"]
        if c:
            unidades = max(c["k"] - c["k0"], 1)
            est[e["id"]][kind] = c["setup_s"] + c["loop_s"] * max(c["n"] - c["k0"], 1) / unidades
        else:
            est[e["id"]][kind] = None            # el experimento fallo en este dispositivo
        barra.update(1)
    barra.close()
    return est


def print_estimates(exps, est, kinds, cfg_times) -> None:
    print("\nTIEMPO ESTIMADO POR EXPERIMENTO (extrapolado desde "
          f"{CALIB_SECONDS:.0f} s de calculo real)")
    print(f"{'exp':<5}{'prefiere':<10}" + "".join(f"{k.upper():>16}" for k in kinds) + "  titulo")
    for e in exps:
        celdas = "".join(
            f"{(fmt_time(est[e['id']][k]) if est[e['id']].get(k) is not None else 'falla'):>16}"
            for k in kinds)
        print(f"{e['id']:<5}{e['prefiere']:<10}{celdas}  {e['titulo'][:60]}")
    print("\nTIEMPO DE PARED ESTIMADO POR CONFIGURACION")
    for i, (cfg, label, t) in enumerate(cfg_times, 1):
        print(f"  {i}) {label:<58} {fmt_time(t) if t is not None else 'no estimado':>14}")
    print("La estimacion supone costo uniforme por unidad de trabajo; tomala como orden "
          "de magnitud.\n")


# ------------------------------------------------------------------ ejecucion
def execute(exps, slots, hybrid, mode, run_dir, seed, est, monitor=None):
    peso = {e["id"]: (est.get(e["id"], {}).get("cpu") or est.get(e["id"], {}).get("gpu") or 1.0)
            for e in exps}
    for e in exps:                                   # peso segun el dispositivo probable
        kinds = {s["kind"] for s in slots if eligible(e, s, hybrid)}
        vals = [est.get(e["id"], {}).get(k) for k in kinds]
        vals = [v for v in vals if v]
        if vals:
            peso[e["id"]] = min(vals)
    total = sum(peso.values())
    barra_total = tqdm(total=100.0, desc="TOTAL", position=0, leave=True, dynamic_ncols=True,
                       bar_format="{desc} {percentage:5.1f}%|{bar}| transcurrido {elapsed} "
                                  "restante {remaining} {postfix}")
    pend, lock, resultados, hechos = por_peso(exps, est), threading.Lock(), {}, [0]

    def avanzar(delta):
        barra_total.update(max(0.0, min(delta, 100.0 - barra_total.n)))

    def worker(i, slot):
        barra = tqdm(total=1, desc=f"{slot['device']:<7} en espera", position=i + 1,
                     leave=True, dynamic_ncols=True,
                     bar_format="{desc} {percentage:5.1f}%|{bar}| {elapsed}<{remaining} {postfix}")
        while True:
            with lock:
                cand = [e for e in pend if eligible(e, slot, hybrid)]
                if not cand:
                    break
                e = cand[0]
                pend.remove(e)
            barra.reset(total=1)
            barra.set_description_str(f"{slot['device']:<7} {e['id']}")
            estado = {"frac": 0.0}

            def on_progress(p, e=e, estado=estado):
                frac = min(1.0, p["k"] / max(p["n"], 1))
                barra.total, barra.n = p["n"], p["k"]
                barra.set_postfix_str(p.get("msg", "")[:30], refresh=False)
                barra.refresh()
                with lock:
                    avanzar(100.0 * (frac - estado["frac"]) * peso[e["id"]] / total)
                estado["frac"] = frac

            outdir = run_dir / e["modulo"]
            outdir.mkdir(parents=True, exist_ok=True)
            t0 = time.perf_counter()
            with open(outdir / "log.txt", "w", encoding="utf-8") as log:
                out = run_child(e, slot["device"], slot["threads"], mode, outdir, seed,
                                on_progress=on_progress, log=log,
                                vram_gb=slot.get("vram_gb", 0))
            res = out["result"] or {"exp": e["modulo"], "estado": "ERROR", "checks": [],
                                    "metricas": {}, "device": slot["device"],
                                    "error": "el proceso termino sin resultado: "
                                             + " | ".join(out["tail"][-3:])}
            res.setdefault("tiempo_s", round(time.perf_counter() - t0, 3))
            res["id"], res["titulo"] = e["id"], e["titulo"]
            with lock:
                resultados[e["id"]] = res
                hechos[0] += 1
                avanzar(100.0 * (1.0 - estado["frac"]) * peso[e["id"]] / total)
                uso = f" | {monitor.linea}" if monitor is not None and monitor.linea else ""
                barra_total.set_postfix_str(f"{hechos[0]}/{len(exps)} exp{uso}")
        barra.set_description_str(f"{slot['device']:<7} listo")
        barra.refresh()
        barra.close()

    hilos = [threading.Thread(target=worker, args=(i, s), daemon=True)
             for i, s in enumerate(slots)]
    for h in hilos:
        h.start()
        time.sleep(0.5)              # la GPU de mayor VRAM toma primero lo mas pesado
    for h in hilos:
        h.join()
    barra_total.close()
    for e in pend:                                   # sin ranura compatible
        resultados[e["id"]] = {"id": e["id"], "titulo": e["titulo"], "estado": "ERROR",
                               "checks": [], "metricas": {}, "device": "-", "tiempo_s": 0.0,
                               "error": "ninguna ranura compatible: revisa 'prefiere' y "
                                        "'vram_gb' en META frente a la configuracion elegida"}
    return resultados


# --------------------------------------------------------------------- reporte
def closure_table(resultados, mode):
    """Cruza closure_matrix.csv con las verificaciones de los experimentos."""
    por_claim = {}
    for r in resultados.values():
        for c in r.get("checks", []):
            por_claim.setdefault(c["claim_id"], []).append((r["id"], c))
    filas, vistos = [], set()
    matriz = ROOT / "closure_matrix.csv"
    declarados = list(csv.DictReader(open(matriz, encoding="utf-8"))) if matriz.exists() else []
    for d in declarados:
        cid = d["claim_id"]
        vistos.add(cid)
        cs = por_claim.get(cid, [])
        if not cs:
            estado = "SIN_EVIDENCIA"
        elif all(c["cumple"] for _, c in cs):
            estado = "CIERRA"
        else:
            estado = "NO_CIERRA"
        if mode == "pilot" and estado == "CIERRA":
            estado = "CIERRA_PILOTO"
        det = "; ".join(f"{eid}: {c['descripcion']} = {c['valor']:.6g} ({c['op']} "
                        f"{c['tolerancia']}) {'OK' if c['cumple'] else 'FALLA'}" for eid, c in cs)
        filas.append({**d, "estado": estado, "evidencia": det})
    for cid, cs in por_claim.items():
        if cid not in vistos:
            filas.append({"claim_id": cid, "clase": "NO_DECLARADO", "enunciado": "",
                          "modo_de_cierre": "", "experimento": ",".join(e for e, _ in cs),
                          "criterio_predeclarado": "", "estado": "NO_DECLARADO",
                          "evidencia": "verificacion sin fila en closure_matrix.csv"})
    return filas


def write_reports(run_dir, rep, cfg, resultados, est, mode):
    (run_dir / "hardware_report.json").write_text(
        json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    (run_dir / "run_config.json").write_text(
        json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    orden = sorted(resultados.values(), key=lambda r: r["id"])
    with open(run_dir / "summary.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["exp", "titulo", "estado", "dispositivo", "tiempo_real_s",
                    "tiempo_estimado_s", "vram_pico_gb", "error"])
        for r in orden:
            kind = "gpu" if str(r.get("device", "")).startswith("cuda") else "cpu"
            e = est.get(r["id"], {}).get(kind)
            w.writerow([r["id"], r["titulo"], r["estado"], r.get("device"), r.get("tiempo_s"),
                        round(e, 1) if e else "", r.get("vram_pico_gb", ""), r.get("error", "")])
    filas = closure_table(resultados, mode)
    if filas:
        with open(run_dir / "closure_matrix_result.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(filas[0].keys()))
            w.writeheader()
            w.writerows(filas)
    abiertos = [f for f in filas if f["estado"] not in ("CIERRA",)]
    md = [f"# Resultados de la corrida {run_dir.name}", "",
          f"Modo: {mode}. Configuracion: {cfg['configuracion']}. "
          f"Tiempo de pared: {fmt_time(cfg['tiempo_pared_s'])}.", ""]
    if mode == "pilot":
        md += ["Corrida piloto: sirve para comprobar que el pack funciona. Sus cifras no "
               "cierran ningun enunciado del articulo; para eso se requiere `--mode full`.", ""]
    md += ["## Experimentos", "", "| Exp | Estado | Dispositivo | Tiempo | Titulo |",
           "|---|---|---|---|---|"]
    for r in orden:
        md.append(f"| {r['id']} | {r['estado']} | {r.get('device')} | "
                  f"{fmt_time(r.get('tiempo_s', 0))} | {r['titulo']} |")
    md += ["", "## Matriz de cierre", "", "| Enunciado | Clase | Estado | Evidencia |",
           "|---|---|---|---|"]
    for f in filas:
        md.append(f"| {f['claim_id']} | {f['clase']} | {f['estado']} | {f['evidencia']} |")
    md += ["", "## Metricas", ""]
    for r in orden:
        md.append(f"- {r['id']}: `{json.dumps(r.get('metricas', {}), ensure_ascii=False)}`")
        if r.get("error"):
            md.append(f"  - error: {r['error']}")
    (run_dir / "RESULTS_SUMMARY.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return filas, abiertos


def manifest_and_zip(run_dir: Path) -> Path:
    lines, omit = [], []
    files = sorted(p for p in run_dir.rglob("*") if p.is_file())
    for p in files:
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        lines.append(f"{h.hexdigest()}  {p.relative_to(run_dir).as_posix()}")
    (run_dir / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")
    zpath = run_dir.parent / f"{run_dir.name}_PARA_SUBIR.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files + [run_dir / "MANIFEST.sha256"]:
            if p.stat().st_size > MAX_FILE_MB_IN_ZIP * 2**20:
                omit.append(p.relative_to(run_dir).as_posix())
                continue
            z.write(p, f"{run_dir.name}/{p.relative_to(run_dir).as_posix()}")
        if omit:
            z.writestr(f"{run_dir.name}/ARCHIVOS_OMITIDOS.txt",
                       f"Archivos mayores a {MAX_FILE_MB_IN_ZIP} MB que quedaron solo en disco:\n"
                       + "\n".join(omit) + "\n")
    return zpath


# ------------------------------------------------------------------------ main
def ask(prompt: str, default: str) -> str:
    try:
        r = input(f"{prompt} [{default}]: ").strip()
    except EOFError:
        r = ""
    return r or default


def main() -> int:
    reexec_in_venv()
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--device", choices=DEVICE_CHOICES, default="ask")
    ap.add_argument("--mode", choices=["pilot", "full"], default=None)
    ap.add_argument("--workers", type=int, default=None, help="hilos o procesos de CPU")
    ap.add_argument("--only", default="", help="lista separada por comas, p. ej. E01,E03")
    ap.add_argument("--seed", type=int, default=20261213)
    ap.add_argument("--results-dir", default=None)
    ap.add_argument("--no-estimate", action="store_true", help="omite la calibracion de tiempos")
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--no-turbo", action="store_true", help="omite la fase 0 de gpu_turbo")
    ap.add_argument("--turbo-configurar", action="store_true",
                    help="aplica TDR, plan de energia y variables de maquina (consola admin)")
    ap.add_argument("--turbo-diagnostico", action="store_true",
                    help="mide TFLOPS, memoria y PCIe de cada GPU antes de correr")
    ap.add_argument("--yes", action="store_true", help="no pide confirmacion")
    a = ap.parse_args()
    interactivo = sys.stdin.isatty() and not a.yes

    from common import hardware, turbo
    base = results_base(a.results_dir)
    os.environ["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
    resumen_turbo = {"omitido": True}
    if not a.no_turbo:                   # gpu_turbo.py es lo primero que parte
        resumen_turbo = turbo.fase_cero(a.turbo_configurar, a.turbo_diagnostico,
                                        interactivo, base)
    print("Verificando software y hardware...", flush=True)
    rep = hardware.full_report(sys.executable)
    print(hardware.format_report(rep))
    print(f"Carpeta de resultados: {base}")
    if a.check_only:
        base.mkdir(parents=True, exist_ok=True)
        (base / "hardware_report.json").write_text(
            json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
        return 0

    exps = discover()
    if a.only:
        pedir = {x.strip().upper() for x in a.only.split(",")}
        exps = [e for e in exps if e["id"].upper() in pedir]
    if not exps:
        print("No hay experimentos que ejecutar.")
        return 2
    print(f"\nExperimentos del pack ({len(exps)}):")
    for e in exps:
        print(f"  {e['id']}  [{e.get('tipo', '?'):<13}] prefiere {e['prefiere']:<4} {e['titulo']}")

    gpus = rep.get("gpus_operativas", [])
    info = rep.get("gpus_info", {})
    fisicos = rep["cpu"]["nucleos_fisicos"]
    mode = a.mode or (ask("\nModo: pilot (comprobacion corta) o full (resultados del articulo)",
                          "pilot") if interactivo else "pilot")
    if mode not in ("pilot", "full"):
        mode = "pilot"
    workers = a.workers or (int(ask(f"Hilos de CPU a usar (fisicos: {fisicos}, logicos: "
                                    f"{rep['cpu']['nucleos_logicos']})", str(fisicos)))
                            if interactivo else fisicos)
    cfgs = available_configs(gpus, info)
    nombres = [c for c, _ in cfgs]

    est = {e["id"]: {} for e in exps}
    cfg_times = [(c, lab, None) for c, lab in cfgs]
    if not a.no_estimate:
        if a.device in ("ask", "auto"):
            kinds = ["cpu"] + (["gpu"] if gpus else [])
        else:
            kinds = sorted({s["kind"] for s in build_slots(a.device, workers, gpus, info)}) \
                if a.device in nombres else ["cpu"]
        print(f"\nCalibrando {len(exps)} experimentos en {', '.join(kinds).upper()} "
              f"(hasta {CALIB_SECONDS:.0f} s cada uno)...")
        est = calibrate(exps, kinds, workers, gpus, mode, a.seed, info)
        cfg_times = []
        for c, lab in cfgs:
            slots = build_slots(c, workers, gpus, info)
            if {s["kind"] for s in slots} <= set(kinds):
                cfg_times.append((c, lab, simulate(exps, slots, est, c == "hybrid")))
            else:
                cfg_times.append((c, lab, None))
        print_estimates(exps, est, kinds, cfg_times)

    config = a.device
    if config == "ask" and interactivo:
        if a.no_estimate:
            for i, (c, lab) in enumerate(cfgs, 1):
                print(f"  {i}) {lab}")
        validos = [t for _, _, t in cfg_times if t is not None]
        por_defecto = 1 + min(range(len(cfg_times)),
                              key=lambda i: cfg_times[i][2] if cfg_times[i][2] is not None
                              else float("inf")) if validos else 1
        sel = ask("Elige la configuracion de computo (numero)", str(por_defecto))
        config = nombres[int(sel) - 1] if sel.isdigit() and 1 <= int(sel) <= len(nombres) \
            else nombres[por_defecto - 1]
    elif config in ("ask", "auto"):
        validos = [(t, c) for c, _, t in cfg_times if t is not None]
        config = min(validos)[1] if validos else ("hybrid" if gpus else "cpu")
    if config not in nombres:
        print(f"La configuracion '{config}' no esta disponible en este equipo "
              f"(GPU operativas: {gpus}). Se usa CPU.")
        config = "cpu"

    slots = build_slots(config, workers, gpus, info)
    t_est = dict((c, t) for c, _, t in cfg_times).get(config)
    print(f"\nConfiguracion elegida: {config}  |  modo: {mode}  |  ranuras: "
          + ", ".join(f"{s['device']}"
                      + (f" {s['nombre']} {s['vram_gb']} GB" if s["kind"] == "gpu" else "")
                      + f" ({s['threads']} hilos)" for s in slots))
    if t_est is not None:
        fin = dt.datetime.now() + dt.timedelta(seconds=t_est)
        print(f"Tiempo estimado: {fmt_time(t_est)} (termino aproximado {fin:%H:%M del %d-%m-%Y})")
    if interactivo and ask("Iniciar el calculo? (s/n)", "s").lower() not in ("s", "si", "y"):
        print("Cancelado.")
        return 0

    run_dir = base / f"RUN_{dt.datetime.now():%Y%m%d_%H%M%S}_{mode}"
    run_dir.mkdir(parents=True, exist_ok=True)
    if (ROOT / "closure_matrix.csv").exists():
        shutil.copy2(ROOT / "closure_matrix.csv", run_dir / "closure_matrix.csv")
    print(f"Resultados en: {run_dir}\n")
    monitor = turbo.MonitorGPU(run_dir / "gpu_monitor.csv")
    monitor.start()
    t0 = time.perf_counter()
    resultados = execute(exps, slots, config == "hybrid", mode, run_dir, a.seed, est, monitor)
    pared = time.perf_counter() - t0
    monitor.detener()
    monitor.join(timeout=15)
    print("\n" * (len(slots) + 1))

    cfg = {"configuracion": config, "modo": mode, "hilos": workers, "semilla": a.seed,
           "ranuras": slots, "tiempo_pared_s": round(pared, 2),
           "tiempo_estimado_s": round(t_est, 2) if t_est is not None else None,
           "estimaciones_s": est, "fecha": dt.datetime.now().isoformat(timespec="seconds"),
           "pack": ROOT.name, "argv": sys.argv[1:], "gpu_turbo": resumen_turbo,
           "temperatura_maxima_c": monitor.max_temp}
    filas, abiertos = write_reports(run_dir, rep, cfg, resultados, est, mode)
    zpath = manifest_and_zip(run_dir)

    print("=" * 78)
    print(f"RESUMEN  (tiempo de pared {fmt_time(pared)}"
          + (f", estimado {fmt_time(t_est)}" if t_est is not None else "") + ")")
    print("=" * 78)
    for r in sorted(resultados.values(), key=lambda r: r["id"]):
        print(f"  {r['id']}  {r['estado']:<13} {str(r.get('device')):<8} "
              f"{fmt_time(r.get('tiempo_s', 0)):>12}  {r['titulo'][:44]}")
        if r.get("error"):
            print(f"        error: {r['error'][:200]}")
    for g, t in sorted(monitor.max_temp.items()):
        print(f"  GPU {g}: temperatura maxima {t:.0f} C"
              + ("  (paso de 85 C: revisa ventilacion o limita potencia con "
                 "gpu_turbo.py potencia)" if g in monitor.avisos else ""))
    print("\nMATRIZ DE CIERRE")
    for f in filas:
        print(f"  {f['claim_id']:<6} {f['clase']:<22} {f['estado']}")
    if mode == "pilot":
        print("\nCorrida piloto: valida el pack, no cierra enunciados. Ejecuta --mode full.")
    elif abiertos:
        print(f"\nQuedan {len(abiertos)} enunciados sin cerrar: "
              + ", ".join(f["claim_id"] for f in abiertos))
    else:
        print("\nTodos los enunciados declarados cierran con su criterio.")
    print(f"\nCarpeta de la corrida : {run_dir}")
    print(f"ZIP para subir        : {zpath}")
    return 0 if all(r["estado"] != "ERROR" for r in resultados.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
