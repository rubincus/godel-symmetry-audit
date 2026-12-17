#!/usr/bin/env python3
"""
gpu_turbo.py  |  Optimización de RTX 5070 Ti + RTX 5070 (Blackwell, sm_120) en Windows Server 2022.

Ejecutar con el python del .venv del proyecto. Los subcomandos marcados [admin]
requieren una consola abierta "Como administrador".

  python gpu_turbo.py inventario                 estado de GPUs, driver, PCIe, potencia
  python gpu_turbo.py configurar        [admin]  TDR=60 s, plan Alto rendimiento, variables de entorno
  python gpu_turbo.py potencia --ti 250 --no-ti 210 [--persistir]   [admin]  límites de potencia
  python gpu_turbo.py instalar                   PyTorch cu128 en ESTE intérprete
  python gpu_turbo.py diagnostico                TFLOPS FP64/FP32/TF32/BF16/FP16, memoria, PCIe
  python gpu_turbo.py lanzar exp1.py exp2.py ... reparte experimentos: un proceso por GPU
  python gpu_turbo.py todo              [admin]  inventario + configurar + instalar + diagnostico
  python gpu_turbo.py revertir          [admin]  restaura TDR desde el respaldo

Uso como módulo dentro de tus experimentos:
  from gpu_turbo import preparar
  dev = preparar()          # TF32 activo, cuDNN benchmark, asignador expandible
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import platform
import queue
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

ES_WINDOWS = platform.system() == "Windows"
AQUI = Path(__file__).resolve().parent
RESPALDO = AQUI / "gpu_turbo_respaldo_tdr.json"
ALLOC_CONF = "expandable_segments:True"
TORCH_INDEX = "https://download.pytorch.org/whl/cu128"


# --------------------------------------------------------------------------- utilidades
def titulo(t: str) -> None:
    print(f"\n{'=' * 70}\n{t}\n{'=' * 70}")


def es_admin() -> bool:
    if not ES_WINDOWS:
        return os.geteuid() == 0
    import ctypes
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def exigir_admin() -> None:
    if not es_admin():
        sys.exit("Este paso necesita una consola 'Ejecutar como administrador'.")


def smi_path() -> str | None:
    p = shutil.which("nvidia-smi")
    if p:
        return p
    cand = Path(r"C:\Windows\System32\nvidia-smi.exe")
    return str(cand) if cand.exists() else None


def smi(*args: str) -> str:
    exe = smi_path()
    if not exe:
        raise RuntimeError("No encuentro nvidia-smi. Instala el driver NVIDIA R570 o superior.")
    return subprocess.run([exe, *args], capture_output=True, text=True, check=True).stdout


def listar_gpus() -> list[dict]:
    """GPUs en orden de bus PCI (el mismo que usa nvidia-smi)."""
    campos = "index,name,memory.total,pcie.link.gen.current,pcie.link.gen.max," \
             "pcie.link.width.current,pcie.link.width.max,power.limit,power.max_limit," \
             "temperature.gpu,driver_version"
    out = smi(f"--query-gpu={campos}", "--format=csv,noheader,nounits")
    gpus = []
    for linea in out.strip().splitlines():
        v = [x.strip() for x in linea.split(",")]
        gpus.append(dict(index=int(v[0]), name=v[1], mem_mib=int(float(v[2])),
                         gen=v[3], gen_max=v[4], width=v[5], width_max=v[6],
                         pl=v[7], pl_max=v[8], temp=v[9], driver=v[10]))
    return gpus


# --------------------------------------------------------------------------- inventario
def cmd_inventario(_=None) -> None:
    titulo("INVENTARIO")
    print(f"Python {sys.version.split()[0]} | {platform.system()} {platform.release()} | admin={es_admin()}")
    print(f"Intérprete: {sys.executable}")
    try:
        gpus = listar_gpus()
    except Exception as e:
        print(f"ERROR: {e}")
        return
    for g in gpus:
        print(f"GPU {g['index']}: {g['name']} | {g['mem_mib']/1024:.1f} GiB | driver {g['driver']}")
        print(f"   PCIe Gen {g['gen']}/{g['gen_max']}  x{g['width']}/x{g['width_max']} | "
              f"potencia {g['pl']}/{g['pl_max']} W | {g['temp']} °C")
        if g["width"] != g["width_max"]:
            print("   ATENCIÓN: ancho PCIe menor al máximo. Revisa la ranura (debe ser x16).")
    try:
        mayor = int(gpus[0]["driver"].split(".")[0])
        if mayor < 570:
            print("ATENCIÓN: driver anterior a R570, sin soporte completo para Blackwell.")
    except Exception:
        pass


# --------------------------------------------------------------------------- configurar
TDR_CLAVE = r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers"
TDR_VALORES = {"TdrDelay": 60, "TdrDdiDelay": 60}
PLAN_ALTO = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"


def cmd_configurar(_=None) -> None:
    titulo("CONFIGURACIÓN DE SISTEMA")
    if not ES_WINDOWS:
        print("Solo aplica a Windows. En Linux no hay TDR ni plan de energía que ajustar.")
        return
    exigir_admin()
    import winreg

    # 1. respaldo + TDR
    previos = {}
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, TDR_CLAVE, 0,
                        winreg.KEY_READ | winreg.KEY_WRITE) as k:
        for nombre, valor in TDR_VALORES.items():
            try:
                previos[nombre] = winreg.QueryValueEx(k, nombre)[0]
            except FileNotFoundError:
                previos[nombre] = None
            winreg.SetValueEx(k, nombre, 0, winreg.REG_DWORD, valor)
    if not RESPALDO.exists():
        RESPALDO.write_text(json.dumps({"fecha": dt.datetime.now().isoformat(), "tdr": previos}, indent=2))
        print(f"Respaldo TDR: {RESPALDO}")
    print(f"TDR: {TDR_VALORES} (antes: {previos}). Requiere reinicio.")

    # 2. plan de energía
    r = subprocess.run(["powercfg", "-setactive", PLAN_ALTO], capture_output=True, text=True)
    print("Plan de energía Alto rendimiento:", "OK" if r.returncode == 0 else r.stderr.strip())

    # 3. variables de entorno de máquina
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                        r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment",
                        0, winreg.KEY_WRITE) as k:
        winreg.SetValueEx(k, "PYTORCH_CUDA_ALLOC_CONF", 0, winreg.REG_SZ, ALLOC_CONF)
        winreg.SetValueEx(k, "CUDA_DEVICE_ORDER", 0, winreg.REG_SZ, "PCI_BUS_ID")
    print(f"Variables de máquina: PYTORCH_CUDA_ALLOC_CONF={ALLOC_CONF}, CUDA_DEVICE_ORDER=PCI_BUS_ID")
    print("Abre una consola nueva (o reinicia) para que las variables apliquen.")


def cmd_revertir(_=None) -> None:
    titulo("REVERTIR TDR")
    exigir_admin()
    if not RESPALDO.exists():
        sys.exit(f"No existe {RESPALDO}")
    import winreg
    previos = json.loads(RESPALDO.read_text())["tdr"]
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, TDR_CLAVE, 0, winreg.KEY_WRITE) as k:
        for nombre, valor in previos.items():
            if valor is None:
                try:
                    winreg.DeleteValue(k, nombre)
                except FileNotFoundError:
                    pass
            else:
                winreg.SetValueEx(k, nombre, 0, winreg.REG_DWORD, int(valor))
    print(f"TDR restaurado a {previos}. Reinicia para aplicar.")


# --------------------------------------------------------------------------- potencia
def cmd_potencia(a) -> None:
    titulo("LÍMITE DE POTENCIA")
    exigir_admin()
    for g in listar_gpus():
        es_ti = "5070 Ti" in g["name"]
        w = a.ti if es_ti else a.no_ti
        if w:
            r = subprocess.run([smi_path(), "-i", str(g["index"]), "-pl", str(w)],
                               capture_output=True, text=True)
            print(f"GPU {g['index']} {g['name']}: {w} W ->", (r.stdout or r.stderr).strip())
    if a.persistir and ES_WINDOWS:
        tr = f'"{sys.executable}" "{Path(__file__).resolve()}" potencia'
        if a.ti:
            tr += f" --ti {a.ti}"
        if a.no_ti:
            tr += f" --no-ti {a.no_ti}"
        r = subprocess.run(["schtasks", "/Create", "/TN", "GPU_Turbo_Potencia", "/SC", "ONSTART",
                            "/RU", "SYSTEM", "/RL", "HIGHEST", "/F", "/TR", tr],
                           capture_output=True, text=True)
        print("Tarea al inicio GPU_Turbo_Potencia:", (r.stdout or r.stderr).strip())
        print("Para quitarla: schtasks /Delete /TN GPU_Turbo_Potencia /F")


# --------------------------------------------------------------------------- instalar
def cmd_instalar(_=None) -> None:
    titulo("INSTALAR PYTORCH CON SOPORTE sm_120")
    print(f"Intérprete destino: {sys.executable}")
    if sys.prefix == sys.base_prefix:
        print("ATENCIÓN: no estás dentro de un .venv; se instalará en el Python global.")
    subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", "pip"], check=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", "torch",
                    "--index-url", TORCH_INDEX], check=True)
    if ES_WINDOWS:
        subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", "triton-windows"])
    out = subprocess.run([sys.executable, "-c",
                          "import torch;print(torch.__version__, torch.version.cuda, torch.cuda.get_arch_list())"],
                         capture_output=True, text=True)
    print(out.stdout or out.stderr)


# --------------------------------------------------------------------------- módulo para experimentos
def preparar(gpu: int | None = None, determinista: bool = False):
    """Llamar al inicio de cada experimento. Devuelve el torch.device a usar."""
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", ALLOC_CONF)
    import torch
    if not torch.cuda.is_available():
        print("[gpu_turbo] CUDA no disponible, se usa CPU.")
        return torch.device("cpu")
    if "sm_120" not in torch.cuda.get_arch_list():
        print("[gpu_turbo] ATENCIÓN: esta build de PyTorch no trae sm_120. Ejecuta: python gpu_turbo.py instalar")
    torch.set_float32_matmul_precision("high")      # TF32 en matmul FP32
    torch.backends.cudnn.allow_tf32 = True
    torch.backends.cudnn.benchmark = not determinista
    if determinista:
        torch.use_deterministic_algorithms(True, warn_only=True)
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    dev = torch.device(f"cuda:{gpu if gpu is not None else 0}")
    torch.cuda.set_device(dev)
    p = torch.cuda.get_device_properties(dev)
    print(f"[gpu_turbo] {p.name} | {p.total_memory/2**30:.1f} GiB | TF32 activo")
    return dev


# --------------------------------------------------------------------------- diagnóstico
def _bench(torch, dev, n, dtype, tf32, iters):
    torch.backends.cuda.matmul.allow_tf32 = tf32
    a = torch.randn(n, n, device=dev, dtype=dtype)
    b = torch.randn(n, n, device=dev, dtype=dtype)
    for _ in range(3):
        a @ b
    torch.cuda.synchronize(dev)
    e0, e1 = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
    e0.record()
    for _ in range(iters):
        a @ b
    e1.record()
    torch.cuda.synchronize(dev)
    s = e0.elapsed_time(e1) / 1e3 / iters
    del a, b
    torch.cuda.empty_cache()
    return 2 * n ** 3 / s / 1e12


def _copia(torch, dev, mib, h2d):
    n = mib * 2 ** 20 // 4
    if h2d:
        x = torch.empty(n, dtype=torch.float32).pin_memory()
        y = torch.empty(n, dtype=torch.float32, device=dev)
        factor = 1
    else:
        x = torch.empty(n, dtype=torch.float32, device=dev)
        y = torch.empty_like(x)
        factor = 2
    y.copy_(x, non_blocking=True)
    torch.cuda.synchronize(dev)
    e0, e1 = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
    e0.record()
    for _ in range(10):
        y.copy_(x, non_blocking=True)
    e1.record()
    torch.cuda.synchronize(dev)
    s = e0.elapsed_time(e1) / 1e3 / 10
    del x, y
    torch.cuda.empty_cache()
    return factor * mib * 2 ** 20 / s / 1e9


def cmd_diagnostico(a=None) -> None:
    titulo("DIAGNÓSTICO DE RENDIMIENTO")
    os.environ.setdefault("CUDA_DEVICE_ORDER", "PCI_BUS_ID")
    try:
        import torch
    except ImportError:
        sys.exit("PyTorch no está instalado en este intérprete. Ejecuta: python gpu_turbo.py instalar")
    print(f"PyTorch {torch.__version__} | CUDA {torch.version.cuda} | cuDNN {torch.backends.cudnn.version()}")
    if not torch.cuda.is_available():
        sys.exit("CUDA no disponible.")
    archs = torch.cuda.get_arch_list()
    print("Arquitecturas:", archs, "" if "sm_120" in archs else "  <-- FALTA sm_120")
    n = getattr(a, "n", 8192) if a else 8192
    filas = []
    for i in range(torch.cuda.device_count()):
        dev = torch.device(f"cuda:{i}")
        p = torch.cuda.get_device_properties(i)
        print(f"\nGPU {i}: {p.name} | sm_{p.major}{p.minor} | {p.total_memory/2**30:.1f} GiB | {p.multi_processor_count} SMs")
        r = {"gpu": i, "nombre": p.name,
             "FP64": _bench(torch, dev, 4096, torch.float64, False, 3),
             "FP32": _bench(torch, dev, n, torch.float32, False, 10),
             "TF32": _bench(torch, dev, n, torch.float32, True, 10),
             "BF16": _bench(torch, dev, n, torch.bfloat16, False, 10),
             "FP16": _bench(torch, dev, n, torch.float16, False, 10),
             "mem_GBs": _copia(torch, dev, 1024, False),
             "pcie_GBs": _copia(torch, dev, 512, True)}
        for k in ("FP64", "FP32", "TF32", "BF16", "FP16"):
            print(f"   GEMM {k}: {r[k]:8.2f} TFLOPS")
        print(f"   FP32/FP64 = {r['FP32']/r['FP64']:.0f}x")
        print(f"   Memoria  : {r['mem_GBs']:8.1f} GB/s")
        print(f"   PCIe H2D : {r['pcie_GBs']:8.1f} GB/s  (Gen4 x16 ~25; si ves ~12 está en x8)")
        filas.append(r)
    torch.backends.cuda.matmul.allow_tf32 = False
    salida = AQUI / f"diagnostico_gpu_{dt.datetime.now():%Y%m%d_%H%M%S}.csv"
    with open(salida, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)
    print(f"\nResultados guardados en {salida}")


# --------------------------------------------------------------------------- lanzador
def cmd_lanzar(a) -> None:
    """Cola compartida; cada GPU toma el siguiente experimento al quedar libre.
    La GPU de mayor memoria arranca primero, así recibe los experimentos de la cabeza
    de la lista: pon los más pesados al principio."""
    titulo("LANZADOR DE EXPERIMENTOS")
    scripts = [Path(s).resolve() for s in a.scripts]
    for s in scripts:
        if not s.exists():
            sys.exit(f"No existe {s}")
    if a.gpus:
        gpus = [{"index": int(x), "name": f"GPU {x}", "mem_mib": 0} for x in a.gpus.split(",")]
    else:
        gpus = sorted(listar_gpus(), key=lambda g: -g["mem_mib"])
    if not gpus:
        sys.exit("No hay GPUs.")
    logs = Path(a.salida).resolve() / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    hilos_cpu = max(1, (os.cpu_count() or 8) // (2 * len(gpus)))

    cola: queue.Queue = queue.Queue()
    for s in scripts:
        cola.put(s)
    resultados, candado = [], threading.Lock()

    def trabajador(g):
        while True:
            try:
                s = cola.get_nowait()
            except queue.Empty:
                return
            env = os.environ.copy()
            env.update(CUDA_DEVICE_ORDER="PCI_BUS_ID", CUDA_VISIBLE_DEVICES=str(g["index"]),
                       PYTORCH_CUDA_ALLOC_CONF=ALLOC_CONF, OMP_NUM_THREADS=str(hilos_cpu),
                       MKL_NUM_THREADS=str(hilos_cpu), PYTHONUNBUFFERED="1")
            log = logs / f"{s.stem}.log"
            t0 = time.time()
            with candado:
                print(f"[inicio] {s.name} -> GPU {g['index']} {g['name']}")
            with open(log, "w", encoding="utf-8") as f:
                rc = subprocess.run([sys.executable, str(s), *a.args], cwd=s.parent, env=env,
                                    stdout=f, stderr=subprocess.STDOUT).returncode
            dur = time.time() - t0
            with candado:
                estado = "OK" if rc == 0 else f"ERROR rc={rc}"
                print(f"[fin]    {s.name} | GPU {g['index']} | {dur/60:.1f} min | {estado}")
                resultados.append(dict(script=s.name, gpu=g["index"], nombre_gpu=g["name"],
                                       minutos=round(dur / 60, 2), rc=rc, log=str(log)))
            cola.task_done()

    hilos = []
    for g in gpus:
        h = threading.Thread(target=trabajador, args=(g,), daemon=True)
        h.start()
        hilos.append(h)
        time.sleep(0.5)  # la primera GPU (mayor memoria) toma primero
    for h in hilos:
        h.join()

    resumen = Path(a.salida).resolve() / "resumen_lanzador.csv"
    with open(resumen, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["script", "gpu", "nombre_gpu", "minutos", "rc", "log"])
        w.writeheader()
        w.writerows(resultados)
    fallos = sum(r["rc"] != 0 for r in resultados)
    print(f"\n{len(resultados)} experimentos, {fallos} con error. Resumen: {resumen}")


# --------------------------------------------------------------------------- todo
def cmd_todo(a) -> None:
    cmd_inventario()
    cmd_configurar()
    cmd_instalar()
    # el diagnóstico corre en un proceso nuevo para cargar el torch recién instalado
    subprocess.run([sys.executable, str(Path(__file__).resolve()), "diagnostico"])
    print("\nListo. Reinicia el equipo para que el TDR tome efecto.")


# --------------------------------------------------------------------------- CLI
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("inventario").set_defaults(f=cmd_inventario)
    sub.add_parser("configurar").set_defaults(f=cmd_configurar)
    sub.add_parser("revertir").set_defaults(f=cmd_revertir)
    sub.add_parser("instalar").set_defaults(f=cmd_instalar)
    sub.add_parser("todo").set_defaults(f=cmd_todo)
    p = sub.add_parser("diagnostico")
    p.add_argument("--n", type=int, default=8192)
    p.set_defaults(f=cmd_diagnostico)
    p = sub.add_parser("potencia")
    p.add_argument("--ti", type=int, default=0, help="W para la RTX 5070 Ti")
    p.add_argument("--no-ti", type=int, default=0, help="W para la RTX 5070")
    p.add_argument("--persistir", action="store_true", help="reaplicar en cada arranque")
    p.set_defaults(f=cmd_potencia)
    p = sub.add_parser("lanzar")
    p.add_argument("scripts", nargs="+", help="experimentos .py, los más pesados primero")
    p.add_argument("--gpus", default="", help="índices forzados, ej. 0,1")
    p.add_argument("--salida", default="Results_of_Modelation")
    p.add_argument("--args", nargs=argparse.REMAINDER, default=[], help="argumentos para cada script")
    p.set_defaults(f=cmd_lanzar)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
