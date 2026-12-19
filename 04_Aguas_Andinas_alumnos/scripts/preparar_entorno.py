"""Crea el entorno del caso desde cualquier directorio, sin instalación global."""
from pathlib import Path
import os
import subprocess
import sys
import venv

RAIZ = Path(__file__).resolve().parents[1]


def main():
    if sys.version_info[:2] != (3, 12):
        raise SystemExit("Ejecuta este script con Python 3.12: python3.12 scripts/preparar_entorno.py")
    destino = RAIZ / ".venv"
    python = destino / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        print("Creando .venv con Python 3.12…", flush=True)
        venv.EnvBuilder(with_pip=True).create(destino)
    version = subprocess.check_output(
        [str(python), "-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
        text=True,
    ).strip()
    if version != "3.12":
        raise SystemExit("La .venv existente no usa Python 3.12. Renómbrala y vuelve a preparar el entorno.")
    env = os.environ.copy()
    env.update({
        "PIP_DISABLE_PIP_VERSION_CHECK": "1",
        "PIP_CACHE_DIR": str(RAIZ / ".cache/pip"),
        "MPLCONFIGDIR": str(RAIZ / ".cache/matplotlib"),
        "IPYTHONDIR": str(RAIZ / ".ipython"),
        "JUPYTER_CONFIG_DIR": str(RAIZ / ".jupyter"),
        "JUPYTER_DATA_DIR": str(RAIZ / ".jupyter/data"),
        "JUPYTER_RUNTIME_DIR": str(RAIZ / ".jupyter/runtime"),
    })
    lock = RAIZ / "requirements.lock"
    if not lock.is_file():
        raise SystemExit("Falta requirements.lock; restaura el archivo de versiones fijadas.")
    comandos = [
        [str(python), "-m", "pip", "install", "-r", str(lock)],
        [str(python), "-m", "pip", "check"],
        [str(python), "-m", "ipykernel", "install", "--prefix", str(destino),
         "--name", "aguas-andinas", "--display-name", "Aguas Andinas (Python 3.12)"],
        [str(python), str(RAIZ / "scripts/verificar_entorno.py")],
    ]
    for comando in comandos:
        subprocess.run(comando, cwd=RAIZ, env=env, check=True)
    print("Listo. Desde la raíz del repositorio: make notebook", flush=True)


if __name__ == "__main__":
    main()
