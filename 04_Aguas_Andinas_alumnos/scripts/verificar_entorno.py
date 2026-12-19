"""Comprueba dependencias, fuentes, parser y ejecución del notebook original."""
from importlib import import_module, metadata
from pathlib import Path
import json
import os
import platform
import subprocess
import sys
import tempfile

RAIZ = Path(__file__).resolve().parents[1]
PAQUETES = {
    "pandas": "pandas", "numpy": "numpy", "matplotlib": "matplotlib",
    "seaborn": "seaborn", "plotly": "plotly", "streamlit": "streamlit",
    "jupyterlab": "jupyterlab", "ipykernel": "ipykernel", "nbconvert": "nbconvert",
    "openpyxl": "openpyxl", "pyarrow": "pyarrow", "python-docx": "docx",
    "pypdf": "pypdf", "reportlab": "reportlab",
}


def main():
    if sys.version_info[:2] != (3, 12) or sys.prefix == sys.base_prefix:
        raise SystemExit("Usa el Python 3.12 de .venv para verificar el proyecto.")
    for variable, ruta in {
        "MPLCONFIGDIR": ".cache/matplotlib", "IPYTHONDIR": ".ipython",
        "JUPYTER_CONFIG_DIR": ".jupyter", "JUPYTER_DATA_DIR": ".jupyter/data",
        "JUPYTER_RUNTIME_DIR": ".jupyter/runtime",
    }.items():
        os.environ[variable] = str(RAIZ / ruta)
        (RAIZ / ruta).mkdir(parents=True, exist_ok=True)
    versiones = {}
    for paquete, modulo in PAQUETES.items():
        import_module(modulo)
        versiones[paquete] = metadata.version(paquete)
    print("Dependencias importadas:", json.dumps(versiones, ensure_ascii=False), flush=True)
    subprocess.run([sys.executable, "-m", "pip", "check"], check=True)

    sys.path.insert(0, str(RAIZ / "E1"))
    import comun
    comun.verificar_hashes()
    lotes = comun.cargar_lotes(concatenar=False)
    esperadas = {"base": 130972, "actualizacion": 22432, "ampliacion": 100000}
    for lote, tabla in lotes.items():
        if len(tabla) != esperadas[lote] or len(tabla.columns) != 12:
            raise RuntimeError(f"Estructura inesperada en {lote}: {tabla.shape}")
    crudo = comun.cargar_lotes()
    exploratorio = comun.parse_exploratorio(crudo)
    if len(exploratorio) != 253404 or len(exploratorio) != len(crudo):
        raise RuntimeError("El parser cambió la cantidad de filas.")
    if str(exploratorio["fecha"].dt.tz) != "UTC":
        raise RuntimeError("Las fechas deben conservar UTC.")
    print("Fuentes intactas; 3 lotes, 253.404 filas; parser exploratorio y UTC correctos.", flush=True)

    import pandas as pd
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import plotly.express as px
    with tempfile.TemporaryDirectory(prefix="aguas-andinas-") as temporal:
        carpeta = Path(temporal)
        muestra = pd.DataFrame({"sector": ["A-S00", "A-S01"], "valor": [1.5, 2.0]})
        muestra.to_excel(carpeta / "tabla.xlsx", index=False)
        muestra.to_parquet(carpeta / "tabla.parquet", index=False)
        pd.testing.assert_frame_equal(muestra, pd.read_excel(carpeta / "tabla.xlsx"))
        pd.testing.assert_frame_equal(muestra, pd.read_parquet(carpeta / "tabla.parquet"))
        figura, eje = plt.subplots()
        eje.bar(muestra["sector"], muestra["valor"])
        figura.savefig(carpeta / "grafico.png")
        plt.close(figura)
        px.bar(muestra, x="sector", y="valor").write_html(carpeta / "grafico.html")
        subprocess.run([
            sys.executable, "-m", "nbconvert", "--execute", "--to", "notebook",
            "--ExecutePreprocessor.timeout=120", "--ExecutePreprocessor.kernel_name=aguas-andinas",
            "--output-dir", str(carpeta), str(RAIZ / "00_inicio.ipynb"),
        ], cwd=RAIZ, env=os.environ.copy(), check=True)
    comun.verificar_hashes()
    salida = RAIZ / ".entorno"
    salida.mkdir(exist_ok=True)
    (salida / "versiones-probadas.txt").write_text(
        subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True), encoding="utf-8",
    )
    (salida / "sistema.json").write_text(json.dumps({
        "python": platform.python_version(), "sistema": platform.platform(),
        "arquitectura": platform.machine(), "paquetes": versiones,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("OK: Excel, Parquet, gráficos y notebook ejecutado desde cero. Versiones en .entorno/.")


if __name__ == "__main__":
    main()
