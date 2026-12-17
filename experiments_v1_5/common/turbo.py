"""Fase 0 del lanzador: gpu_turbo.py parte primero y deja el equipo listo.

Lo que se hace siempre (no requiere administrador ni cambia el sistema):
  - inventario de GPU, driver, enlace PCIe, potencia y temperatura;
  - variables de proceso CUDA_DEVICE_ORDER=PCI_BUS_ID y PYTORCH_CUDA_ALLOC_CONF,
    que heredan todos los experimentos de esta corrida;
  - revision de solo lectura del TDR, del plan de energia y de las variables de maquina.

Lo que cambia el sistema (registro, plan de energia, variables de maquina) se
aplica solo con consola de administrador y con consentimiento: pregunta en modo
interactivo o bandera --turbo-configurar. Los limites de potencia quedan manuales.
"""
from __future__ import annotations

import csv
import os
import platform
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ES_WINDOWS = platform.system() == "Windows"


def cargar():
    try:
        sys.path.insert(0, str(ROOT))
        import gpu_turbo
        return gpu_turbo
    except Exception as exc:
        print(f"[turbo] no se pudo cargar gpu_turbo.py: {exc}")
        return None


def entorno_proceso(gt) -> None:
    """Variables que heredan los procesos hijos. El orden PCI hace que el indice
    de torch coincida con el de nvidia-smi (por defecto torch ordena por rapidez)."""
    os.environ["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF",
                          getattr(gt, "ALLOC_CONF", "expandable_segments:True"))


def pendientes_sistema(gt) -> list:
    """Revision de solo lectura de lo que 'gpu_turbo.py configurar' ajusta."""
    if not ES_WINDOWS or gt is None:
        return []
    faltan = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, gt.TDR_CLAVE) as k:
            for nombre, valor in gt.TDR_VALORES.items():
                try:
                    actual = winreg.QueryValueEx(k, nombre)[0]
                except FileNotFoundError:
                    actual = None
                if actual is None or int(actual) < int(valor):
                    faltan.append(f"{nombre}={actual} (recomendado {valor} s: evita que Windows "
                                  "reinicie el driver en calculos largos)")
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment") as k:
            for nombre in ("PYTORCH_CUDA_ALLOC_CONF", "CUDA_DEVICE_ORDER"):
                try:
                    winreg.QueryValueEx(k, nombre)
                except FileNotFoundError:
                    faltan.append(f"variable de maquina {nombre} sin definir")
    except Exception as exc:
        faltan.append(f"no se pudo leer el registro: {exc}")
    try:
        out = subprocess.run(["powercfg", "/getactivescheme"], capture_output=True, text=True,
                             timeout=20).stdout.lower()
        if gt.PLAN_ALTO not in out:
            faltan.append("plan de energia distinto de Alto rendimiento")
    except Exception:
        pass
    return faltan


def fase_cero(configurar: bool, diagnostico: bool, interactivo: bool, destino: Path) -> dict:
    """Devuelve un resumen que el lanzador guarda en run_config.json."""
    print("=" * 78 + "\nFASE 0: gpu_turbo (preparacion del equipo)\n" + "=" * 78)
    gt = cargar()
    resumen = {"cargado": gt is not None, "pendientes": [], "configurado_ahora": False,
               "diagnostico": None, "gpus_smi": []}
    if gt is None:
        os.environ["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
        return resumen
    entorno_proceso(gt)
    try:
        gt.cmd_inventario()
        if gt.smi_path():
            resumen["gpus_smi"] = gt.listar_gpus()
    except Exception as exc:
        print(f"[turbo] inventario no disponible: {exc}")
    for g in resumen["gpus_smi"]:
        if g["width"] != g["width_max"]:
            print(f"[turbo] GPU {g['index']}: enlace PCIe x{g['width']} de x{g['width_max']}. "
                  "La transferencia CPU-GPU queda limitada; revisa la ranura.")
    pend = pendientes_sistema(gt)
    resumen["pendientes"] = pend
    if pend:
        print("\n[turbo] Ajustes de sistema pendientes:")
        for p in pend:
            print(f"   - {p}")
        if gt.es_admin():
            aplicar = configurar
            if not aplicar and interactivo:
                r = input("[turbo] Aplicar ahora (TDR 60 s, plan Alto rendimiento, variables de "
                          "maquina)? El TDR exige reiniciar. (s/n) [s]: ").strip().lower()
                aplicar = r in ("", "s", "si", "y")
            if aplicar:
                try:
                    gt.cmd_configurar()
                    resumen["configurado_ahora"] = True
                except SystemExit as exc:
                    print(f"[turbo] configurar no se aplico: {exc}")
            else:
                print("[turbo] Sin cambios de sistema. Para aplicarlos: --turbo-configurar")
        else:
            print("[turbo] Esta consola no es de administrador. Para aplicarlos, abre una "
                  "consola 'Como administrador' y ejecuta:\n"
                  f"          \"{sys.executable}\" gpu_turbo.py configurar")
    elif ES_WINDOWS:
        print("[turbo] TDR, plan de energia y variables de maquina ya estan ajustados.")
    if diagnostico:
        print("\n[turbo] Diagnostico de rendimiento (1 a 2 minutos)...")
        subprocess.run([sys.executable, str(ROOT / "gpu_turbo.py"), "diagnostico"], cwd=ROOT)
        destino.mkdir(parents=True, exist_ok=True)
        for f in sorted(ROOT.glob("diagnostico_gpu_*.csv")):
            shutil.move(str(f), str(destino / f.name))
            resumen["diagnostico"] = str(destino / f.name)
    print("[turbo] Variables de esta corrida: CUDA_DEVICE_ORDER=PCI_BUS_ID, "
          f"PYTORCH_CUDA_ALLOC_CONF={os.environ.get('PYTORCH_CUDA_ALLOC_CONF')}\n")
    return resumen


class MonitorGPU(threading.Thread):
    """Muestrea nvidia-smi cada pocos segundos, escribe gpu_monitor.csv y entrega
    una linea corta para la barra total. Avisa una vez si una GPU pasa de 85 C."""

    CAMPOS = "index,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw"

    def __init__(self, salida: Path, periodo: float = 5.0):
        super().__init__(daemon=True)
        self.salida, self.periodo = salida, periodo
        self.exe = shutil.which("nvidia-smi")
        self.linea, self.max_temp, self.avisos = "", {}, []
        self._alto = threading.Event()

    def run(self) -> None:
        if not self.exe:
            return
        with open(self.salida, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["t_s", "gpu", "uso_pct", "vram_usada_mib", "vram_total_mib", "temp_c",
                        "potencia_w"])
            t0 = time.time()
            while not self._alto.wait(self.periodo):
                try:
                    out = subprocess.run([self.exe, f"--query-gpu={self.CAMPOS}",
                                          "--format=csv,noheader,nounits"], capture_output=True,
                                         text=True, timeout=10).stdout
                except Exception:
                    continue
                partes = []
                for fila in out.strip().splitlines():
                    v = [x.strip() for x in fila.split(",")]
                    if len(v) < 6:
                        continue
                    w.writerow([round(time.time() - t0, 1)] + v)
                    partes.append(f"G{v[0]} {v[1]}% {float(v[2]) / 1024:.1f}G {v[4]}C")
                    try:
                        temp = float(v[4])
                        self.max_temp[v[0]] = max(self.max_temp.get(v[0], 0.0), temp)
                        if temp >= 85 and v[0] not in self.avisos:
                            self.avisos.append(v[0])
                    except ValueError:
                        pass
                fh.flush()
                self.linea = " | ".join(partes)

    def detener(self) -> None:
        self._alto.set()
