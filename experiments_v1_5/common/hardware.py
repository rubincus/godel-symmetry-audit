"""Inventario de software y hardware del equipo de calculo.

Uso directo:  python -m common.hardware            (informe completo en JSON)
              python -m common.hardware --probe-torch   (solo la sonda de torch/CUDA)

La sonda de torch corre en un subproceso para que el lanzador no retenga
memoria de GPU mientras los experimentos se ejecutan.
"""
from __future__ import annotations

import importlib.metadata as md
import json
import os
import platform
import shutil
import subprocess
import sys

# Paquetes que el informe revisa. Agrega aqui los que use el pack concreto.
PACKAGES = [
    "numpy", "scipy", "sympy", "mpmath", "pandas", "matplotlib", "tqdm", "psutil",
    "threadpoolctl", "numba", "torch", "torchdiffeq", "torch-geometric", "deepxde",
    "cupy-cuda12x", "jax", "optuna", "pymoo", "scikit-learn", "h5py", "openpyxl", "z3-solver",
]

MIN_TORCH_BLACKWELL = (2, 7)      # RTX serie 50 (sm_120) exige torch >= 2.7
MIN_CUDA_BLACKWELL = (12, 8)      # compilado con CUDA >= 12.8


def _run(cmd, timeout=30):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return out.stdout.strip() if out.returncode == 0 else ""
    except Exception:
        return ""


def cpu_name() -> str:
    system = platform.system()
    if system == "Windows":
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                 r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except Exception:
            return os.environ.get("PROCESSOR_IDENTIFIER", platform.processor())
    if system == "Linux":
        try:
            with open("/proc/cpuinfo", encoding="utf-8") as fh:
                for line in fh:
                    if line.lower().startswith("model name"):
                        return line.split(":", 1)[1].strip()
        except Exception:
            pass
    if system == "Darwin":
        return _run(["sysctl", "-n", "machdep.cpu.brand_string"]) or platform.processor()
    return platform.processor() or "desconocido"


def cpu_info() -> dict:
    info = {"modelo": cpu_name(), "nucleos_logicos": os.cpu_count() or 1,
            "nucleos_fisicos": None, "ram_total_gb": None, "ram_libre_gb": None}
    try:
        import psutil
        info["nucleos_fisicos"] = psutil.cpu_count(logical=False)
        vm = psutil.virtual_memory()
        info["ram_total_gb"] = round(vm.total / 2**30, 1)
        info["ram_libre_gb"] = round(vm.available / 2**30, 1)
    except Exception:
        pass
    if not info["nucleos_fisicos"]:
        info["nucleos_fisicos"] = max(1, info["nucleos_logicos"] // 2)
    return info


def package_versions() -> dict:
    out = {}
    for name in PACKAGES:
        try:
            out[name] = md.version(name)
        except md.PackageNotFoundError:
            out[name] = None
    return out


def nvidia_smi() -> list:
    if not shutil.which("nvidia-smi"):
        return []
    q = "index,name,memory.total,memory.used,driver_version,temperature.gpu,utilization.gpu"
    raw = _run(["nvidia-smi", f"--query-gpu={q}", "--format=csv,noheader,nounits"])
    gpus = []
    for line in raw.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 7:
            gpus.append({"indice": int(parts[0]), "nombre": parts[1],
                         "vram_total_mb": float(parts[2]), "vram_usada_mb": float(parts[3]),
                         "driver": parts[4], "temp_c": parts[5], "uso_pct": parts[6]})
    return gpus


def probe_torch() -> dict:
    """Importa torch, lista las GPU y ejecuta una operacion real en cada una."""
    res = {"instalado": False, "version": None, "cuda_compilada": None, "cudnn": None,
           "cuda_disponible": False, "arquitecturas": [], "gpus": [], "avisos": []}
    os.environ["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"    # mismo indice que nvidia-smi
    try:
        import torch
    except Exception as exc:                      # torch ausente o roto
        res["avisos"].append(f"torch no se pudo importar: {exc}")
        return res
    res.update(instalado=True, version=torch.__version__, cuda_compilada=torch.version.cuda,
               cuda_disponible=bool(torch.cuda.is_available()))
    try:
        res["cudnn"] = torch.backends.cudnn.version()
    except Exception:
        pass
    if not res["cuda_disponible"]:
        res["avisos"].append("torch no ve ninguna GPU CUDA (build solo CPU, driver ausente "
                             "o entorno equivocado).")
        return res
    try:
        res["arquitecturas"] = list(torch.cuda.get_arch_list())
    except Exception:
        pass
    for i in range(torch.cuda.device_count()):
        g = {"indice": i, "nombre": torch.cuda.get_device_name(i), "operativa": False}
        try:
            cap = torch.cuda.get_device_capability(i)
            g["capacidad"] = f"sm_{cap[0]}{cap[1]}"
            g["vram_total_gb"] = round(torch.cuda.get_device_properties(i).total_memory / 2**30, 1)
            a = torch.randn(1024, 1024, device=f"cuda:{i}")
            b = (a @ a).sum()
            torch.cuda.synchronize(i)
            g["operativa"] = bool(torch.isfinite(b).item())
            if res["arquitecturas"] and g["capacidad"] not in res["arquitecturas"]:
                res["avisos"].append(
                    f"GPU {i} ({g['nombre']}, {g['capacidad']}) no figura en las arquitecturas "
                    f"del build de torch {res['arquitecturas']}.")
        except Exception as exc:
            g["error"] = str(exc)[:300]
            res["avisos"].append(
                f"GPU {i} ({g['nombre']}) fallo la prueba de calculo: {str(exc)[:200]}. "
                "Las RTX serie 50 (sm_120) exigen torch >= 2.7 compilado con CUDA >= 12.8 "
                "(pip install torch --index-url https://download.pytorch.org/whl/cu128).")
        res["gpus"].append(g)
    return res


def _ver_tuple(text):
    nums = []
    for tok in (text or "").replace("+", ".").split("."):
        if tok.isdigit():
            nums.append(int(tok))
        else:
            break
    return tuple(nums)


def full_report(python_exe: str | None = None) -> dict:
    python_exe = python_exe or sys.executable
    rep = {
        "sistema": {"so": f"{platform.system()} {platform.release()}",
                    "version_so": platform.version(), "maquina": platform.machine(),
                    "python": sys.version.split()[0], "ejecutable": python_exe},
        "cpu": cpu_info(),
        "paquetes": package_versions(),
        "nvidia_smi": nvidia_smi(),
        "torch": None,
        "avisos": [],
    }
    raw = ""
    try:
        out = subprocess.run([python_exe, "-m", "common.hardware", "--probe-torch"],
                             capture_output=True, text=True, timeout=180,
                             cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        raw = out.stdout.strip().splitlines()[-1] if out.stdout.strip() else ""
        rep["torch"] = json.loads(raw)
    except Exception as exc:
        rep["torch"] = {"instalado": False, "cuda_disponible": False, "gpus": [],
                        "avisos": [f"la sonda de torch fallo: {exc} {raw[:200]}"]}
    t = rep["torch"]
    rep["avisos"].extend(t.get("avisos", []))
    serie50 = [g for g in rep["nvidia_smi"] if "RTX 50" in g["nombre"]]
    if serie50 and t.get("instalado"):
        if _ver_tuple(t.get("version")) < MIN_TORCH_BLACKWELL or \
                _ver_tuple(t.get("cuda_compilada")) < MIN_CUDA_BLACKWELL:
            rep["avisos"].append(
                f"Hay GPU RTX serie 50 y torch {t.get('version')} (CUDA {t.get('cuda_compilada')}) "
                "no las soporta: se requiere torch >= 2.7 con CUDA >= 12.8.")
    if rep["nvidia_smi"] and not t.get("cuda_disponible"):
        rep["avisos"].append("nvidia-smi ve GPU pero torch no: revisa que el .venv tenga el "
                             "build CUDA de torch y no el de CPU.")
    if sys.version_info < (3, 10):
        rep["avisos"].append("Python < 3.10: el pack se probo con Python 3.10 a 3.13.")
    for req in ("numpy", "tqdm", "psutil"):
        if rep["paquetes"].get(req) is None:
            rep["avisos"].append(f"Falta el paquete {req}: ejecuta INSTALAR_DEPENDENCIAS.")
    # GPU operativas ordenadas de mayor a menor VRAM: la mas grande recibe lo mas pesado
    ops = sorted((g for g in t.get("gpus", []) if g.get("operativa")),
                 key=lambda g: -(g.get("vram_total_gb") or 0))
    rep["gpus_operativas"] = [g["indice"] for g in ops]
    rep["gpus_info"] = {str(g["indice"]): {"nombre": g["nombre"],
                                           "vram_gb": g.get("vram_total_gb") or 0} for g in ops}
    for g in rep["nvidia_smi"]:
        if g["vram_usada_mb"] > 1500:
            rep["avisos"].append(
                f"GPU {g['indice']} ya tiene {g['vram_usada_mb'] / 1024:.1f} GB de VRAM ocupados "
                "por otros procesos: cierralos antes de la corrida full.")
    libre = rep["cpu"].get("ram_libre_gb")
    if libre is not None and libre < 16:
        rep["avisos"].append(f"Solo {libre} GB de RAM libres: reduce --workers o cierra procesos.")
    return rep


def format_report(rep: dict) -> str:
    c, s, t = rep["cpu"], rep["sistema"], rep["torch"] or {}
    lines = ["=" * 78, "VERIFICACION DE SOFTWARE Y HARDWARE", "=" * 78,
             f"Sistema operativo : {s['so']} ({s['maquina']})",
             f"Python            : {s['python']}  [{s['ejecutable']}]",
             f"CPU               : {c['modelo']}",
             f"Nucleos           : {c['nucleos_fisicos']} fisicos / {c['nucleos_logicos']} logicos",
             f"RAM               : {c['ram_total_gb']} GB total, {c['ram_libre_gb']} GB libres",
             f"torch             : {t.get('version')}  CUDA {t.get('cuda_compilada')}  "
             f"cuDNN {t.get('cudnn')}"]
    smi = {g["indice"]: g for g in rep["nvidia_smi"]}
    if t.get("gpus"):
        for g in t["gpus"]:
            extra = smi.get(g["indice"], {})
            estado = "OPERATIVA" if g.get("operativa") else "NO OPERATIVA"
            lines.append(f"GPU {g['indice']}             : {g['nombre']}  {g.get('capacidad', '')}  "
                         f"{g.get('vram_total_gb', '?')} GB  driver {extra.get('driver', '?')}  "
                         f"[{estado}]")
    elif rep["nvidia_smi"]:
        for g in rep["nvidia_smi"]:
            lines.append(f"GPU {g['indice']}             : {g['nombre']} (visible para nvidia-smi, "
                         "no para torch)")
    else:
        lines.append("GPU               : ninguna detectada")
    inst = [f"{k} {v}" for k, v in rep["paquetes"].items() if v]
    falt = [k for k, v in rep["paquetes"].items() if not v]
    lines.append("Paquetes          : " + ", ".join(inst))
    if falt:
        lines.append("No instalados     : " + ", ".join(falt))
    for a in rep["avisos"]:
        lines.append(f"AVISO             : {a}")
    lines.append("=" * 78)
    return "\n".join(lines)


if __name__ == "__main__":
    if "--probe-torch" in sys.argv:
        print(json.dumps(probe_torch()))
    else:
        r = full_report()
        print(format_report(r))
