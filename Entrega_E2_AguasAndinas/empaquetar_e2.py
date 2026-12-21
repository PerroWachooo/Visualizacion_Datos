"""Verifica el estado de la entrega integrada (E2) y arma Integrada_Aguas_Andinas_EquipoXX.zip.

Uso desde Entrega_E2_AguasAndinas/ (con el venv activo):

    python empaquetar_e2.py                        # estado ✅/🟡/❌ de todos los requisitos de la pauta
    python empaquetar_e2.py --unir-fichas          # une fichas_kpi + fichas_calidad (+ fichas_visuales) -> fichas_indicadores.csv
    python empaquetar_e2.py --versiones            # actualiza salidas/evidencias/versiones_probadas.txt (Python + pip freeze)
    python empaquetar_e2.py --empaquetar           # genera Integrada_Aguas_Andinas_Equipo04.zip (exige todo ✅ salvo --forzar)
    python empaquetar_e2.py --empaquetar --incluir-datos   # incluye metadatos.json, plantillas y datos/ originales en el ZIP
    python empaquetar_e2.py --probar               # descomprime el ZIP en carpeta temporal y corre pruebas + regeneración
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

import pandas as pd

import limpieza

BASE = Path(__file__).resolve().parent
SALIDAS = BASE / "salidas"
DATOS_PREP = SALIDAS / "datos"
TABLAS = SALIDAS / "tablas"
EVIDENCIAS = SALIDAS / "evidencias"
FIGURAS = SALIDAS / "figuras"

MAX_PAGINAS_SINTESIS = 3
OK, PARCIAL, FALTA = "✅", "🟡", "❌"

ARCHIVOS_CODIGO = (
    "README.md",
    "requirements.txt",
    "limpieza.py",
    "calidad.py",
    "integracion.py",
    "indicadores.py",
    "generar_resultados.py",
    "visualizaciones.py",
    "visualizaciones_v1.py",
    "app.py",
    "app_v1.py",
    "grafico_deficiente.py",
    "pruebas_limpieza.py",
    "pruebas_integracion.py",
    "pruebas_tablero.py",
    "empaquetar_e2.py",
    "INTEGRACION.md",
    "DISENO.md",
    ".streamlit/config.toml",
)

NOTEBOOKS_SECCION = (
    "limpieza_calidad.ipynb",
    "integracion_kpi.ipynb",
    "tablero_diseno.ipynb",
)


def _raiz_curso() -> Path:
    return limpieza.resolver_raiz_datos()


def _columnas_plantilla(nombre: str) -> list[str]:
    ruta = _raiz_curso() / nombre
    return pd.read_csv(ruta, nrows=0).columns.tolist()


def _paginas_pdf(ruta: Path) -> int:
    try:
        js = (
            "ObjC.import('PDFKit'); "
            f"$.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath('{ruta}')).pageCount"
        )
        r = subprocess.run(
            ["osascript", "-l", "JavaScript", "-e", js],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if r.returncode == 0 and r.stdout.strip().isdigit():
            return int(r.stdout.strip())
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    return len(re.findall(rb"/Type\s*/Page(?!s)", ruta.read_bytes()))


def _estado_notebook(ruta: Path) -> tuple[str, str]:
    if not ruta.is_file():
        return FALTA, "no existe todavía"
    nb = json.loads(ruta.read_text(encoding="utf-8"))
    codigo = [
        c for c in nb.get("cells", [])
        if c.get("cell_type") == "code" and "".join(c.get("source", [])).strip()
    ]
    if not codigo:
        return PARCIAL, "sin celdas de código"
    sin_ejecutar = sum(1 for c in codigo if not c.get("execution_count"))
    errores = sum(
        1
        for c in codigo
        for o in c.get("outputs", [])
        if o.get("output_type") == "error"
    )
    if errores:
        return FALTA, f"{errores} celda(s) con error"
    if sin_ejecutar:
        return PARCIAL, f"{sin_ejecutar}/{len(codigo)} celdas sin ejecutar"
    return OK, f"{len(codigo)} celdas ejecutadas sin errores"


def _buscar_primero(candidatos: list[Path]) -> Path | None:
    for c in candidatos:
        if c.is_file():
            return c
    return None


def unir_fichas() -> Path:
    """Une fichas_kpi.csv, fichas_calidad.csv y (si existe) fichas_visuales.csv."""
    cols = _columnas_plantilla("plantilla_fichas_indicadores.csv")
    partes: list[pd.DataFrame] = []
    for nombre in ("fichas_kpi.csv", "fichas_calidad.csv", "fichas_visuales.csv"):
        ruta = TABLAS / nombre
        if not ruta.is_file():
            if nombre == "fichas_visuales.csv":
                continue
            sys.exit(f"Falta {ruta} para unir fichas.")
        df = pd.read_csv(ruta)
        if df.columns.tolist() != cols:
            sys.exit(f"Columnas de {nombre} no coinciden con plantilla_fichas_indicadores.csv")
        partes.append(df)
    unidas = pd.concat(partes, ignore_index=True)
    destino = TABLAS / "fichas_indicadores.csv"
    unidas.to_csv(destino, index=False, encoding="utf-8", lineterminator="\n")
    print(f"Fichas unidas en {destino} ({len(unidas)} filas).")
    return destino


def guardar_versiones() -> Path:
    EVIDENCIAS.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(
        [sys.executable, "-m", "pip", "freeze"],
        capture_output=True,
        text=True,
        check=True,
    )
    destino = EVIDENCIAS / "versiones_probadas.txt"
    encabezado = f"# Python {platform.python_version()} ({platform.platform()})\n"
    destino.write_text(encabezado + r.stdout, encoding="utf-8")
    print(f"Versiones registradas en {destino}.")
    return destino


def revisar(notebook_final: str, pdf_sintesis: str) -> list[tuple[str, str, str, str]]:
    filas: list[tuple[str, str, str, str]] = []

    def add(grupo: str, item: str, estado: str, detalle: str) -> None:
        filas.append((grupo, item, estado, detalle))

    # 1. Datos originales e integridad SHA-256
    try:
        integ = limpieza.verificar_integridad_metadatos(_raiz_curso(), estricto=True)
        ok_all = bool(integ["integridad_ok"].all()) and len(integ) == 8
        add(
            "1. Código y datos",
            "SHA-256 de 8 archivos originales",
            OK if ok_all else FALTA,
            f"{int(integ['integridad_ok'].sum())}/8 intactos en {_raiz_curso().name}",
        )
    except Exception as exc:  # noqa: BLE001
        add("1. Código y datos", "SHA-256 de 8 archivos originales", FALTA, str(exc))

    faltan_cod = [a for a in ARCHIVOS_CODIGO if not (BASE / a).is_file()]
    add(
        "1. Código y datos",
        "Módulos Python, README y requirements",
        OK if not faltan_cod else FALTA,
        f"{len(ARCHIVOS_CODIGO)} archivos presentes" if not faltan_cod else f"faltan: {faltan_cod}",
    )

    # 2. Tablas preparadas y cuarentena
    for nombre in (
        "telemetria_preparada.parquet",
        "calendario_sector_hora.parquet",
        "metas_tidy.csv",
        "kpi_por_periodo.csv",
    ):
        p = DATOS_PREP / nombre
        add(
            "2. Tablas preparadas y cuarentena",
            f"salidas/datos/{nombre}",
            OK if p.is_file() else FALTA,
            f"{p.stat().st_size / 1024:.0f} KB" if p.is_file() else "regenerar con generar_resultados.py",
        )

    for nombre, plantilla in (
        ("cuarentena.csv", None),
        ("bitacora.csv", "plantilla_bitacora.csv"),
        ("matriz_reglas.csv", "plantilla_reglas_calidad.csv"),
        ("comparacion_politicas.csv", None),
        ("metricas_integradas.csv", None),
    ):
        p = TABLAS / nombre
        if not p.is_file():
            add("2. Tablas preparadas y cuarentena", f"salidas/tablas/{nombre}", FALTA, "no existe")
            continue
        cols = pd.read_csv(p, nrows=0).columns.tolist()
        if plantilla:
            esperadas = _columnas_plantilla(plantilla)
            es_ok = cols[: len(esperadas)] == esperadas
            det = "esquema coincide con plantilla" if es_ok else "columnas difieren de plantilla"
            add("2. Tablas preparadas y cuarentena", f"salidas/tablas/{nombre}", OK if es_ok else FALTA, det)
        else:
            n_filas = sum(1 for _ in p.open(encoding="utf-8")) - 1
            add("2. Tablas preparadas y cuarentena", f"salidas/tablas/{nombre}", OK, f"{n_filas} fila(s)")

    # 3. Notebooks (secciones ejecutadas + notebook único integrado)
    for nb_sec in NOTEBOOKS_SECCION:
        est, det = _estado_notebook(BASE / nb_sec)
        add("3. Notebooks", f"Sección {nb_sec}", est, det)

    est_int, det_int = _estado_notebook(BASE / notebook_final)
    if est_int == FALTA:
        det_int = "pendiente de integrar por Sepu (unir las 3 secciones + 4 análisis + hallazgos)"
    add("3. Notebooks", f"Notebook único ({notebook_final})", est_int, det_int)

    # 4. Tablero, diseño y pruebas con usuarios
    figs_ok = all(
        (FIGURAS / f).is_file()
        for f in (
            "byron_boceto_tablero.png",
            "byron_grafico_deficiente.png",
            "byron_grafico_corregido.png",
            "byron_par_deficiente_corregido.png",
        )
    )
    add(
        "4. Tablero y pruebas de usuarios",
        "Boceto y par deficiente/corregido",
        OK if figs_ok else FALTA,
        "4 figuras en salidas/figuras/" if figs_ok else "faltan figuras de diseño",
    )

    diseno_txt = (BASE / "DISENO.md").read_text(encoding="utf-8") if (BASE / "DISENO.md").is_file() else ""
    v2_pendiente = "pendiente de las pruebas con usuarios" in diseno_txt.lower()
    add(
        "4. Tablero y pruebas de usuarios",
        "Tablero V1 congelada y V2 mejorada",
        PARCIAL if v2_pendiente else OK,
        "V1 congelada lista; V2 pendiente de sesiones con usuarios" if v2_pendiente else "V1 y V2 documentadas",
    )

    bitacora_usr = _buscar_primero(
        [
            TABLAS / "pruebas_usuarios.csv",
            TABLAS / "bitacora_pruebas_usuarios.csv",
            TABLAS / "bitacora_usuarios.csv",
            BASE / "pruebas_usuarios.csv",
            BASE / "bitacora_usuarios.csv",
        ]
    )
    if bitacora_usr is None:
        add(
            "4. Tablero y pruebas de usuarios",
            "Bitácora de 3–5 usuarios reales",
            FALTA,
            "pendiente de Sepu (usar columnas de plantilla_pruebas_usuarios.csv)",
        )
    else:
        df_u = pd.read_csv(bitacora_usr)
        cols_u = _columnas_plantilla("plantilla_pruebas_usuarios.csv")
        n_part = df_u["participante_anonimo"].nunique() if "participante_anonimo" in df_u.columns else 0
        ok_u = df_u.columns.tolist() == cols_u and 3 <= n_part <= 5
        add(
            "4. Tablero y pruebas de usuarios",
            f"Bitácora usuarios ({bitacora_usr.name})",
            OK if ok_u else PARCIAL,
            f"{n_part} participantes, {len(df_u)} intentos registrados",
        )

    # 5. Fichas, trazabilidad y síntesis ejecutiva
    cols_ficha = _columnas_plantilla("plantilla_fichas_indicadores.csv")
    for nombre, esperadas_n in (("fichas_kpi.csv", 6), ("fichas_calidad.csv", 6)):
        p = TABLAS / nombre
        if not p.is_file():
            add("5. Fichas, trazabilidad y PDF", nombre, FALTA, "no existe")
            continue
        df_f = pd.read_csv(p)
        sin_acordar = not df_f["umbral"].astype(str).str.contains("Por acordar", case=False, na=False).any()
        ok_f = df_f.columns.tolist() == cols_ficha and len(df_f) == esperadas_n and sin_acordar
        add(
            "5. Fichas, trazabilidad y PDF",
            nombre,
            OK if ok_f else PARCIAL,
            f"{len(df_f)} fichas con umbral y responsable" if ok_f else "revisar columnas o umbrales pendientes",
        )

    p_unidas = TABLAS / "fichas_indicadores.csv"
    if p_unidas.is_file():
        df_all = pd.read_csv(p_unidas)
        n_vis = int((df_all["tipo_KPI_KRI_visual"] == "visual").sum())
        est_u = OK if (len(df_all) >= 14 and n_vis >= 2) else PARCIAL
        det_u = f"{len(df_all)} fichas ({n_vis} de efectividad visual; faltan >=2 de Sepu)" if n_vis < 2 else f"{len(df_all)} fichas completas (6 KPI + 6 KRI + {n_vis} visuales)"
        add("5. Fichas, trazabilidad y PDF", "fichas_indicadores.csv", est_u, det_u)
    else:
        add(
            "5. Fichas, trazabilidad y PDF",
            "fichas_indicadores.csv",
            PARCIAL,
            "correr --unir-fichas (faltan además 2 fichas visuales de Sepu)",
        )

    traz = _buscar_primero([BASE / "trazabilidad_curso.csv", TABLAS / "trazabilidad_curso.csv", _raiz_curso() / "trazabilidad_curso.csv"])
    if traz is not None:
        df_t = pd.read_csv(traz)
        sub_e2 = df_t[df_t["entrega"].astype(str).str.contains("E2|E3", na=False)]
        llenas = int(sub_e2["ruta_o_pagina_evidencia"].notna().sum())
        ok_t = llenas == len(sub_e2) and len(sub_e2) > 0
        add(
            "5. Fichas, trazabilidad y PDF",
            f"Mapa curricular ({traz.name})",
            OK if ok_t else PARCIAL,
            f"{llenas}/{len(sub_e2)} rutas E2/E3 completadas",
        )

    ruta_pdf = BASE / pdf_sintesis
    if ruta_pdf.is_file():
        pags = _paginas_pdf(ruta_pdf)
        add(
            "5. Fichas, trazabilidad y PDF",
            pdf_sintesis,
            OK if 1 <= pags <= MAX_PAGINAS_SINTESIS else FALTA,
            f"{pags} página(s) (máximo {MAX_PAGINAS_SINTESIS})",
        )
    else:
        add(
            "5. Fichas, trazabilidad y PDF",
            pdf_sintesis,
            FALTA,
            f"pendiente de Sepu (PDF de máximo {MAX_PAGINAS_SINTESIS} páginas)",
        )

    ver_txt = EVIDENCIAS / "versiones_probadas.txt"
    add(
        "5. Fichas, trazabilidad y PDF",
        "versiones_probadas.txt",
        OK if ver_txt.is_file() else FALTA,
        "registrado" if ver_txt.is_file() else "correr --versiones",
    )

    return filas


def imprimir(filas: list[tuple[str, str, str, str]]) -> bool:
    grupo_actual = None
    for grupo, item, estado, detalle in filas:
        if grupo != grupo_actual:
            print(f"\n{grupo}")
            grupo_actual = grupo
        print(f"  {estado} {item:<40} {detalle}")
    n_ok = sum(1 for f in filas if f[2] == OK)
    n_par = sum(1 for f in filas if f[2] == PARCIAL)
    n_fal = sum(1 for f in filas if f[2] == FALTA)
    print(f"\nResumen: {n_ok} ✅ listos · {n_par} 🟡 parciales · {n_fal} ❌ pendientes (total {len(filas)}).")
    return n_ok == len(filas)


def empaquetar(
    equipo: str,
    notebook_final: str,
    pdf_sintesis: str,
    incluir_datos: bool,
    forzar: bool,
) -> Path:
    filas = revisar(notebook_final, pdf_sintesis)
    todo_listo = imprimir(filas)
    if not todo_listo and not forzar:
        sys.exit(
            "\nAún hay elementos 🟡/❌ pendientes para el cierre final. "
            "Usa --forzar si deseas generar un ZIP preliminar de prueba."
        )

    if not (TABLAS / "fichas_indicadores.csv").is_file():
        unir_fichas()

    nombre_zip = f"Integrada_Aguas_Andinas_Equipo{equipo}.zip"
    ruta_zip = BASE / nombre_zip
    excluidos = {
        nombre_zip,
        ".DS_Store",
        "__pycache__",
        ".venv",
        ".pytest_cache",
        ".ipynb_checkpoints",
    }

    archivos_a_incluir: list[tuple[Path, str]] = []
    for ruta in sorted(BASE.rglob("*")):
        if not ruta.is_file():
            continue
        rel = ruta.relative_to(BASE)
        if any(parte in excluidos or parte.endswith(".zip") for parte in rel.parts):
            continue
        archivos_a_incluir.append((ruta, rel.as_posix()))

    if incluir_datos:
        raiz = _raiz_curso()
        extras = [
            "metadatos.json",
            "diccionario_datos.csv",
            "trazabilidad_curso.csv",
            "plantilla_bitacora.csv",
            "plantilla_fichas_indicadores.csv",
            "plantilla_pruebas_usuarios.csv",
            "plantilla_reglas_calidad.csv",
        ]
        for nombre in extras:
            p = raiz / nombre
            if p.is_file():
                archivos_a_incluir.append((p, f"04_Aguas_Andinas_alumnos/{nombre}"))
        carpeta_datos = raiz / "datos"
        for p in sorted(carpeta_datos.rglob("*.csv")):
            rel_d = p.relative_to(raiz).as_posix()
            archivos_a_incluir.append((p, f"04_Aguas_Andinas_alumnos/{rel_d}"))

    with zipfile.ZipFile(ruta_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        vistos: set[str] = set()
        for origen, arcname in archivos_a_incluir:
            if arcname in vistos:
                continue
            vistos.add(arcname)
            zf.write(origen, arcname=arcname)

    mb = ruta_zip.stat().st_size / (1024 * 1024)
    modo = "con datos originales incluidos" if incluir_datos else "liviano (usa --incluir-datos para adjuntar datos/)"
    print(f"\nPaquete generado: {ruta_zip} ({mb:.2f} MB, {len(vistos)} archivos, {modo}).")
    return ruta_zip


def probar_zip(equipo: str) -> None:
    ruta_zip = BASE / f"Integrada_Aguas_Andinas_Equipo{equipo}.zip"
    if not ruta_zip.is_file():
        sys.exit(f"No existe {ruta_zip}. Ejecuta primero --empaquetar.")

    with tempfile.TemporaryDirectory() as tmp:
        destino = Path(tmp) / "entrega_limpia"
        with zipfile.ZipFile(ruta_zip, "r") as zf:
            zf.extractall(destino)

        assert (destino / "README.md").is_file(), "README.md debe estar en la raíz del ZIP"
        tiene_datos = (destino / "04_Aguas_Andinas_alumnos" / "metadatos.json").is_file()
        cmd_gen = [sys.executable, "generar_resultados.py"]
        if not tiene_datos:
            cmd_gen.extend(["--raiz-datos", str(_raiz_curso())])

        env = os.environ.copy()
        env.setdefault("MPLCONFIGDIR", str(Path(tmp) / "mpl"))
        print(f"Probando regeneración en carpeta limpia: {destino}")
        subprocess.run(cmd_gen, cwd=destino, env=env, check=True)
        if tiene_datos:
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "-v",
                    "pruebas_limpieza",
                    "pruebas_integracion",
                    "pruebas_tablero",
                ],
                cwd=destino,
                env=env,
                check=True,
            )
        else:
            subprocess.run(
                [sys.executable, "-m", "unittest", "-v", "pruebas_tablero"],
                cwd=destino,
                env=env,
                check=True,
            )
        print("Prueba desde carpeta nueva completada en OK.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--equipo", default="04", help="Número de equipo para el ZIP (por defecto 04)")
    parser.add_argument("--notebook", default="analisis_integrado.ipynb", help="Nombre del notebook único integrado")
    parser.add_argument("--pdf", default="sintesis_ejecutiva.pdf", help="Nombre del PDF de síntesis ejecutiva")
    parser.add_argument("--unir-fichas", action="store_true", help="Une fichas KPI + calidad (+ visuales)")
    parser.add_argument("--versiones", action="store_true", help="Actualiza salidas/evidencias/versiones_probadas.txt")
    parser.add_argument("--empaquetar", action="store_true", help="Genera Integrada_Aguas_Andinas_EquipoXX.zip")
    parser.add_argument("--incluir-datos", action="store_true", help="Incluye datos/ y metadatos.json dentro del ZIP")
    parser.add_argument("--forzar", action="store_true", help="Permite empaquetar aunque falten pendientes de cierre")
    parser.add_argument("--probar", action="store_true", help="Extrae el ZIP en carpeta temporal y verifica ejecución")
    args = parser.parse_args()

    accion = False
    if args.unir_fichas:
        unir_fichas()
        accion = True
    if args.versiones:
        guardar_versiones()
        accion = True
    if args.empaquetar:
        empaquetar(args.equipo, args.notebook, args.pdf, args.incluir_datos, args.forzar)
        accion = True
    if args.probar:
        probar_zip(args.equipo)
        accion = True
    if not accion:
        filas = revisar(args.notebook, args.pdf)
        imprimir(filas)


if __name__ == "__main__":
    main()
