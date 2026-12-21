"""Limpieza reproducible y controles de preparación para Aguas Andinas (E2).

Carga los lotes de telemetría como texto preservando valores crudos y procedencia,
verifica integridad SHA-256 y esquema (R01) sin modificar originales, tipa números (R02)
y fechas UTC con ventana por lote y corte (R03), deduplica copias exactas por columnas
de negocio auditando las retiradas (R04), marca en cuarentena todas las filas involucradas
en conflictos de clave principal o sector-hora validable sin elegir la primera (R05,
separado de R11 que integra José), distingue nulo original de texto no parseable (R06),
normaliza y valida dominios (R07), convierte ambos volúmenes de L a m3 (R09) y valida
rangos físicos sin forzar balances a cero ni rellenar faltantes (R10).

No fija unilateralmente el conjunto crítico de la política A ni la elegibilidad por KPI
de la política B, ni inventa resultados de R08, R11 o R12: acepta máscaras explícitas
y evaluaciones externas al integrar con el resto del equipo.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

RAIZ_DATOS_DEFAULT = Path(__file__).resolve().parent.parent / "04_Aguas_Andinas_alumnos"

LOTES: tuple[str, ...] = ("base", "actualizacion", "ampliacion")

COLS_NEGOCIO: tuple[str, ...] = (
    "medicion_id",
    "fecha",
    "sector_id",
    "volumen_entrada",
    "volumen_salida",
    "unidad_volumen",
    "presion_bar",
    "energia_kwh",
    "minutos_interrupcion",
    "modo_operacion",
    "cargado_en",
)

COLS_NUMERICAS: tuple[str, ...] = (
    "volumen_entrada",
    "volumen_salida",
    "presion_bar",
    "energia_kwh",
    "minutos_interrupcion",
)

COLS_FECHA: tuple[str, ...] = ("fecha", "cargado_en")

COLUMNAS_PLANTILLA_BITACORA: tuple[str, ...] = (
    "id_registro",
    "lote",
    "campo",
    "valor_original",
    "valor_preparado",
    "regla",
    "motivo",
    "accion",
    "fecha_ejecucion",
)

VENTANA_LOTE_UTC: dict[str, tuple[str, str]] = {
    "base": ("2025-01-01T00:00:00Z", "2025-07-01T00:00:00Z"),
    "actualizacion": ("2025-07-01T00:00:00Z", "2025-08-01T00:00:00Z"),
    "ampliacion": ("2025-08-01T00:00:00Z", "2026-01-01T00:00:00Z"),
}

CORTE_LOTE_DEFAULT_UTC: dict[str, str] = {
    "base": "2025-07-08T00:00:00Z",
    "actualizacion": "2025-08-08T00:00:00Z",
    "ampliacion": "2026-01-08T00:00:00Z",
}

DOMINIO_UNIDAD_VOLUMEN: frozenset[str] = frozenset({"m3", "L"})
DOMINIO_MODO_OPERACION: frozenset[str] = frozenset({"normal", "mantenimiento"})

FORMATO_ISO = "%Y-%m-%dT%H:%M:%SZ"
FORMATO_ALT = "%d/%m/%Y %H:%M:%S"

_RE_NUMERO_PUNTO = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)$")
_RE_NUMERO_COMA = re.compile(r"^[+-]?(?:\d+,\d*)$")
_RE_FECHA_ALT = re.compile(r"^\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2}$")


@dataclass
class ResultadoLimpieza:
    """ Contenedor auditable del pipeline de limpieza sobre telemetría."""

    crudo: pd.DataFrame
    deduplicado: pd.DataFrame
    copias_retiradas: pd.DataFrame
    cuarentena: pd.DataFrame
    reporte_r01: pd.DataFrame
    integridad_archivos: pd.DataFrame
    eventos_campo: pd.DataFrame
    bitacora: pd.DataFrame
    evaluaciones_reglas: dict[str, tuple[pd.Series, pd.Series]]
    metadatos: dict[str, Any] = field(default_factory=dict)
    sectores_validos: frozenset[str] = field(default_factory=frozenset)


def resolver_raiz_datos(raiz_datos: str | Path | None = None) -> Path:
    """Resuelve la carpeta raíz donde viven `metadatos.json` y `datos/`."""
    if raiz_datos is not None:
        return Path(raiz_datos).resolve()
    base = Path(__file__).resolve().parent
    for candidato in (base, base / "04_Aguas_Andinas_alumnos", RAIZ_DATOS_DEFAULT):
        if (candidato / "metadatos.json").is_file():
            return candidato
    return RAIZ_DATOS_DEFAULT


def cargar_metadatos(raiz_datos: str | Path | None = None) -> dict[str, Any]:
    """Lee `metadatos.json` desde `raiz_datos`."""
    ruta = resolver_raiz_datos(raiz_datos) / "metadatos.json"
    if not ruta.is_file():
        return {}
    return json.loads(ruta.read_text(encoding="utf-8"))


def cargar_sectores_catalogo(raiz_datos: str | Path | None = None) -> frozenset[str]:
    """Obtiene el conjunto de `sector_id` válidos desde catálogos sin modificar archivos."""
    raiz = resolver_raiz_datos(raiz_datos)
    for rel in ("datos/complementarios/sectores_historial.csv", "datos/dimensiones/sectores.csv"):
        p = raiz / rel
        if p.is_file():
            s = pd.read_csv(p, dtype="string", keep_default_na=False)["sector_id"]
            vals = frozenset(x.strip() for x in s.dropna().tolist() if x.strip())
            if vals:
                return vals
    return frozenset()


def _sha256_canonico_lf(ruta: Path) -> str:
    contenido = ruta.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(contenido).hexdigest()


def verificar_integridad_metadatos(
    raiz_datos: str | Path | None = None,
    metadatos: Mapping[str, Any] | None = None,
    estricto: bool = False,
) -> pd.DataFrame:
    """Verifica existencia, SHA-256, filas y número de columnas contra `metadatos.json`."""
    raiz = resolver_raiz_datos(raiz_datos)
    meta = dict(metadatos) if metadatos is not None else cargar_metadatos(raiz)
    archivos_decl = meta.get("files", [])
    if estricto and not archivos_decl:
        raise ValueError("No hay un inventario de archivos para verificar en metadatos.json.")
    registros: list[dict[str, Any]] = []

    for item in archivos_decl:
        rel = str(item["archivo"])
        ruta = raiz / rel
        esperado_sha = item.get("sha256")
        esperadas_filas = item.get("filas")
        esperadas_cols = item.get("columnas")

        if not ruta.is_file():
            registros.append({
                "archivo": rel,
                "existe": False,
                "sha256_esperado": esperado_sha,
                "sha256_observado": pd.NA,
                "sha256_ok": False,
                "filas_esperadas": esperadas_filas,
                "filas_observadas": pd.NA,
                "filas_ok": False,
                "columnas_esperadas": esperadas_cols,
                "columnas_observadas": pd.NA,
                "columnas_ok": False,
                "integridad_ok": False,
            })
            continue

        sha_obs = _sha256_canonico_lf(ruta)
        df_head = pd.read_csv(ruta, dtype="string", nrows=0)
        cols_obs = len(df_head.columns)
        with ruta.open("r", encoding="utf-8", newline="") as fh:
            # Contar filas CSV reales usando pandas para respetar comillas/saltos
            filas_obs = len(pd.read_csv(fh, dtype="string", usecols=[0])) if cols_obs > 0 else 0

        sha_ok = (esperado_sha is None) or (sha_obs == esperado_sha)
        filas_ok = (esperadas_filas is None) or (filas_obs == int(esperadas_filas))
        cols_ok = (esperadas_cols is None) or (cols_obs == int(esperadas_cols))
        registros.append({
            "archivo": rel,
            "existe": True,
            "sha256_esperado": esperado_sha,
            "sha256_observado": sha_obs,
            "sha256_ok": bool(sha_ok),
            "filas_esperadas": esperadas_filas,
            "filas_observadas": int(filas_obs),
            "filas_ok": bool(filas_ok),
            "columnas_esperadas": esperadas_cols,
            "columnas_observadas": int(cols_obs),
            "columnas_ok": bool(cols_ok),
            "integridad_ok": bool(sha_ok and filas_ok and cols_ok),
        })

    df_rep = pd.DataFrame(registros)
    if estricto and not df_rep.empty and not bool(df_rep["integridad_ok"].all()):
        fallos = df_rep.loc[~df_rep["integridad_ok"], "archivo"].tolist()
        raise ValueError(f"Fallo de integridad contra metadatos.json en: {fallos}")
    return df_rep


def _cortes_por_lote(metadatos: Mapping[str, Any]) -> dict[str, str]:
    return {
        "base": str(metadatos.get("corte_base", CORTE_LOTE_DEFAULT_UTC["base"])),
        "actualizacion": str(metadatos.get("corte_actualizacion", CORTE_LOTE_DEFAULT_UTC["actualizacion"])),
        "ampliacion": str(metadatos.get("corte_ampliacion", CORTE_LOTE_DEFAULT_UTC["ampliacion"])),
    }


def cargar_lotes_crudos(
    raiz_datos: str | Path | None = None,
    lotes: Sequence[str] = LOTES,
    esquema_esperado: Sequence[str] = COLS_NEGOCIO,
    metadatos: Mapping[str, Any] | None = None,
    archivos_por_lote: Mapping[str, str | Path] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Carga los CSV de telemetría como texto preservando valores crudos y audita R01.

    Incluso si un archivo falta o trae columnas faltantes o inesperadas (extra), R01 lo
    registra en `reporte_r01` sin abortar silenciosamente y alinea las columnas esperadas.
    Agrega `lote`, `corte_lote`, `archivo_origen`, `fila_origen` (línea 1-based de datos,
    donde 1 es la primera fila tras el encabezado; `fila_csv` = línea física = fila_origen + 1)
    e `id_trazable` único e inmutable por fila recibida.
    """
    raiz = resolver_raiz_datos(raiz_datos)
    meta = dict(metadatos) if metadatos is not None else cargar_metadatos(raiz)
    nombre_main = str(meta.get("main", "telemetria_horaria"))
    cortes = _cortes_por_lote(meta)
    meta_files = {str(item["archivo"]): item for item in meta.get("files", [])}

    esquema = list(esquema_esperado)
    partes: list[pd.DataFrame] = []
    filas_r01: list[dict[str, Any]] = []

    for lote in lotes:
        if archivos_por_lote is not None and lote in archivos_por_lote:
            ruta = Path(archivos_por_lote[lote])
            try:
                archivo_rel = ruta.resolve().relative_to(raiz).as_posix()
            except ValueError:
                archivo_rel = ruta.as_posix()
        else:
            archivo_rel = f"datos/{lote}/{nombre_main}.csv"
            ruta = raiz / archivo_rel

        decl = meta_files.get(archivo_rel, {})
        sha_esp = decl.get("sha256")
        filas_esp = decl.get("filas")
        cols_esp = decl.get("columnas", len(esquema))

        if not ruta.is_file():
            filas_r01.append({
                "regla_id": "R01",
                "lote": lote,
                "archivo_origen": archivo_rel,
                "archivo_ausente": True,
                "sha256_ok": False,
                "filas_esperadas": filas_esp,
                "filas_recibidas": 0,
                "columnas_esperadas": len(esquema),
                "columnas_recibidas": 0,
                "columnas_faltantes": ";".join(esquema),
                "columnas_inesperadas": "",
                "orden_columnas_exacto": False,
                "cumple_r01": False,
            })
            continue

        sha_obs = _sha256_canonico_lf(ruta)
        sha_ok = (sha_esp is None) or (sha_obs == sha_esp)

        # keep_default_na=False + na_values=[""] preserva textos como "NA" o "PENDIENTE"
        # y convierte únicamente la celda vacía ("") en <NA> según metadatos["nulos"] = "campo vacío".
        df_lote = pd.read_csv(
            ruta,
            dtype="string",
            keep_default_na=False,
            na_values=[""],
            encoding="utf-8",
        )
        cols_obs = list(df_lote.columns)
        faltantes = [c for c in esquema if c not in cols_obs]
        inesperadas = [c for c in cols_obs if c not in esquema]
        orden_exacto = cols_obs == esquema
        filas_ok = (filas_esp is None) or (len(df_lote) == int(filas_esp))
        cols_count_ok = len(cols_obs) == int(cols_esp)
        cumple = (not faltantes) and (not inesperadas) and sha_ok and filas_ok and cols_count_ok

        filas_r01.append({
            "regla_id": "R01",
            "lote": lote,
            "archivo_origen": archivo_rel,
            "archivo_ausente": False,
            "sha256_ok": bool(sha_ok),
            "filas_esperadas": filas_esp,
            "filas_recibidas": int(len(df_lote)),
            "columnas_esperadas": len(esquema),
            "columnas_recibidas": len(cols_obs),
            "columnas_faltantes": ";".join(faltantes),
            "columnas_inesperadas": ";".join(inesperadas),
            "orden_columnas_exacto": bool(orden_exacto),
            "cumple_r01": bool(cumple),
        })

        for c in faltantes:
            df_lote[c] = pd.Series(pd.NA, index=df_lote.index, dtype="string")

        # Conservar valores de columnas extra en JSON por si aparecen en pruebas de esquema
        if inesperadas:
            extra_records = df_lote[inesperadas].to_dict(orient="records")
            extra_json = pd.Series(
                [json.dumps({k: (None if pd.isna(v) else str(v)) for k, v in rec.items()}, ensure_ascii=False)
                 for rec in extra_records],
                index=df_lote.index,
                dtype="string",
            )
        else:
            extra_json = pd.Series(pd.NA, index=df_lote.index, dtype="string")

        df_norm = df_lote[esquema].copy()
        n = len(df_norm)
        fila_origen = pd.Series(np.arange(1, n + 1, dtype=np.int64), index=df_norm.index)
        med_str = df_norm["medicion_id"].fillna("SIN_ID")
        df_norm["lote"] = pd.Series(lote, index=df_norm.index, dtype="string")
        df_norm["corte_lote"] = pd.Series(cortes.get(lote, ""), index=df_norm.index, dtype="string")
        df_norm["archivo_origen"] = pd.Series(archivo_rel, index=df_norm.index, dtype="string")
        df_norm["fila_origen"] = fila_origen
        df_norm["id_trazable"] = (
            df_norm["lote"] + ":" + fila_origen.astype("string") + ":" + med_str
        ).astype("string")
        df_norm["_r01_columnas_extra_json"] = extra_json
        df_norm["_r01_falla_esquema"] = pd.Series(bool(faltantes or inesperadas), index=df_norm.index)
        partes.append(df_norm)

    reporte_r01 = pd.DataFrame(filas_r01)
    if not partes:
        cols_vacias = list(esquema) + [
            "lote", "corte_lote", "archivo_origen", "fila_origen",
            "id_trazable", "_r01_columnas_extra_json", "_r01_falla_esquema",
        ]
        crudo = pd.DataFrame({c: pd.Series(dtype="string") for c in cols_vacias})
        crudo["fila_origen"] = crudo["fila_origen"].astype("int64")
        crudo["_r01_falla_esquema"] = crudo["_r01_falla_esquema"].astype(bool)
    else:
        crudo = pd.concat(partes, ignore_index=True)

    return crudo, reporte_r01


def parsear_numero_contrato(serie: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series]:
    """R02: Convierte serie string con punto decimal o coma decimal (sin miles).

    Devuelve `(valores_float64, flag_coma_decimal, flag_no_parseable)`:
    - `flag_coma_decimal`: True cuando el texto tenía coma decimal válida y se normalizó.
    - `flag_no_parseable`: True cuando el texto original NO era nulo pero no cumple el contrato numérico.
    """
    s = serie.astype("string")
    no_nulo = s.notna()
    limpio = s.str.strip()
    vacio_tras_strip = no_nulo & limpio.eq("")

    es_punto = no_nulo & limpio.str.match(_RE_NUMERO_PUNTO, na=False)
    es_coma = no_nulo & limpio.str.match(_RE_NUMERO_COMA, na=False)
    valido = es_punto | es_coma

    normalizado = limpio.where(~es_coma, limpio.str.replace(",", ".", regex=False))
    valores = pd.to_numeric(normalizado.where(valido), errors="coerce").astype("Float64")
    no_parseable = (no_nulo & ~valido) | vacio_tras_strip | (valido & valores.isna())
    return valores, es_coma.fillna(False).astype(bool), no_parseable.fillna(False).astype(bool)


def parsear_fecha_utc_contrato(serie: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series]:
    """R03: Interpreta ISO 8601 UTC o `dd/mm/YYYY HH:MM:SS` en UTC.

    Devuelve `(fechas_utc, flag_formato_alt_valido, flag_fecha_invalida)`:
    - `flag_formato_alt_valido`: True si venía en `dd/mm/YYYY HH:MM:SS` y corresponde a una fecha real.
    - `flag_fecha_invalida`: True si la celda original NO era nula pero el formato o calendario es inválido
      (por ejemplo `2025-02-30` o `2025-11-31`).
    """
    s = serie.astype("string")
    no_nulo = s.notna()
    limpio = s.str.strip()

    cand_alt = no_nulo & limpio.str.match(_RE_FECHA_ALT, na=False)
    ts_iso = pd.to_datetime(limpio.where(no_nulo & ~cand_alt), format=FORMATO_ISO, utc=True, errors="coerce")
    # Soportar también ISO 8601 con offset explícito +00:00 o fracciones si apareciera en pruebas sintéticas
    faltan_iso = no_nulo & ~cand_alt & ts_iso.isna()
    if bool(faltan_iso.any()):
        # Solo aceptar variantes ISO estrictas YYYY-MM-DD[T ]HH:MM:SS(.fff)(Z|+00:00)
        re_iso_ext = r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
        cand_iso_ext = faltan_iso & limpio.str.match(re_iso_ext, na=False)
        if bool(cand_iso_ext.any()):
            ts_iso_ext = pd.to_datetime(limpio.where(cand_iso_ext), format="ISO8601", utc=True, errors="coerce")
            ts_iso = ts_iso.fillna(ts_iso_ext)

    ts_alt = pd.to_datetime(limpio.where(cand_alt), format=FORMATO_ALT, utc=True, errors="coerce")
    fechas = ts_iso.fillna(ts_alt)

    alt_valido = cand_alt & ts_alt.notna()
    fecha_invalida = no_nulo & fechas.isna()
    return fechas, alt_valido.fillna(False).astype(bool), fecha_invalida.fillna(False).astype(bool)


def deduplicar_copias_exactas(
    crudo: pd.DataFrame,
    cols_negocio: Sequence[str] = COLS_NEGOCIO,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    """R04: Detecta copias exactas usando solo columnas originales de negocio (sin procedencia).

    Conserva la primera aparición, audita cada copia retirada con `id_trazable_conservado`
    y devuelve `(deduplicado, copias_retiradas, mask_copia_en_crudo)`.
    """
    cols = list(cols_negocio)
    if crudo.empty:
        retiradas = crudo.copy()
        retiradas["id_trazable_conservado"] = pd.Series(dtype="string")
        retiradas["lote_conservado"] = pd.Series(dtype="string")
        retiradas["fila_origen_conservada"] = pd.Series(dtype="int64")
        return crudo.copy(), retiradas, pd.Series(dtype=bool)

    # Hash exacto sobre texto crudo distinguiendo <NA> de cadena vacía
    clave_tupla = pd.util.hash_pandas_object(crudo[cols], index=False)
    es_copia = crudo.duplicated(subset=cols, keep="first")

    # Mapear cada hash de contenido exacto a la fila conservada para auditoría completa
    primera_idx = (~es_copia)
    mapa_id = (
        pd.DataFrame({"_h": clave_tupla[primera_idx], "id": crudo.loc[primera_idx, "id_trazable"],
                      "lote_c": crudo.loc[primera_idx, "lote"],
                      "fila_c": crudo.loc[primera_idx, "fila_origen"]})
        .drop_duplicates(subset=["_h"], keep="first")
        .set_index("_h")
    )

    dedup = crudo.loc[~es_copia].copy().reset_index(drop=True)
    retiradas = crudo.loc[es_copia].copy()
    h_ret = clave_tupla.loc[es_copia]
    retiradas["id_trazable_conservado"] = h_ret.map(mapa_id["id"]).astype("string")
    retiradas["lote_conservado"] = h_ret.map(mapa_id["lote_c"]).astype("string")
    retiradas["fila_origen_conservada"] = h_ret.map(mapa_id["fila_c"]).astype("int64")
    retiradas = retiradas.reset_index(drop=True)
    return dedup, retiradas, es_copia.astype(bool)


def _construir_eventos_y_bitacora(
    df: pd.DataFrame,
    copias_retiradas: pd.DataFrame,
    reporte_r01: pd.DataFrame,
    fecha_ejecucion: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Construye eventos detallados por campo/regla y `bitacora` con columnas de plantilla."""
    eventos: list[pd.DataFrame] = []

    def agregar_evento(
        mask: pd.Series,
        campo: str,
        regla: str,
        tipo_evento: str,
        accion: str,
        motivo: str,
        val_orig: pd.Series | str,
        val_prep: pd.Series | str,
    ) -> None:
        m = mask.fillna(False).astype(bool)
        if not bool(m.any()):
            return
        sub = df.loc[m, ["id_trazable", "medicion_id", "lote"]]
        vo = val_orig.loc[m].astype("string") if isinstance(val_orig, pd.Series) else pd.Series(str(val_orig), index=sub.index, dtype="string")
        vp = val_prep.loc[m].astype("string") if isinstance(val_prep, pd.Series) else pd.Series(str(val_prep), index=sub.index, dtype="string")
        ev_df = pd.DataFrame({
            "id_registro": sub["id_trazable"].astype("string"),
            "id_trazable": sub["id_trazable"].astype("string"),
            "lote": sub["lote"].astype("string"),
            "campo": campo,
            "valor_original": vo.fillna(""),
            "valor_preparado": vp.fillna(""),
            "regla": regla,
            "tipo_evento": tipo_evento,
            "motivo": motivo,
            "accion": accion,
            "fecha_ejecucion": fecha_ejecucion,
        })
        eventos.append(ev_df)

    # R01: anomalías de archivo o esquema
    if not reporte_r01.empty:
        mal_r01 = reporte_r01.loc[~reporte_r01["cumple_r01"]]
        for _, r in mal_r01.iterrows():
            motivo_partes = []
            if bool(r["archivo_ausente"]):
                motivo_partes.append("archivo ausente")
            if not bool(r["sha256_ok"]) and not bool(r["archivo_ausente"]):
                motivo_partes.append("hash SHA-256 distinto a metadatos")
            if r["columnas_faltantes"]:
                motivo_partes.append(f"faltan columnas ({r['columnas_faltantes']})")
            if r["columnas_inesperadas"]:
                motivo_partes.append(f"columnas extra ({r['columnas_inesperadas']})")
            eventos.append(pd.DataFrame([{
                "id_registro": f"ARCHIVO:{r['lote']}",
                "id_trazable": f"ARCHIVO:{r['lote']}",
                "lote": str(r["lote"]),
                "campo": "esquema_archivo",
                "valor_original": f"cols={r['columnas_recibidas']};filas={r['filas_recibidas']}",
                "valor_preparado": f"cols_esperadas={r['columnas_esperadas']}",
                "regla": "R01",
                "tipo_evento": "alerta_esquema",
                "motivo": "; ".join(motivo_partes) or "incumplimiento de esquema o conteo esperado",
                "accion": "alerta_r01",
                "fecha_ejecucion": fecha_ejecucion,
            }]))

    # R04: copias exactas retiradas
    if not copias_retiradas.empty:
        eventos.append(pd.DataFrame({
            "id_registro": copias_retiradas["id_trazable"].astype("string"),
            "id_trazable": copias_retiradas["id_trazable"].astype("string"),
            "lote": copias_retiradas["lote"].astype("string"),
            "campo": "fila_completa",
            "valor_original": ("fila_origen=" + copias_retiradas["fila_origen"].astype("string")),
            "valor_preparado": ("conservada=" + copias_retiradas["id_trazable_conservado"].fillna("")),
            "regla": "R04",
            "tipo_evento": "deduplicacion_exacta",
            "motivo": "Copia exacta en las 11 columnas originales de negocio",
            "accion": "retirar_copia_exacta",
            "fecha_ejecucion": fecha_ejecucion,
        }))

    # R02: coma decimal corregida y texto no numérico
    for col in COLS_NUMERICAS:
        agregar_evento(
            df[f"_r02_coma_{col}"],
            campo=col,
            regla="R02",
            tipo_evento="correccion_formato",
            accion="normalizar_coma_decimal",
            motivo="Coma decimal sin separador de miles convertida a punto decimal",
            val_orig=df[f"{col}_raw"],
            val_prep=df[col].astype("string"),
        )
        agregar_evento(
            df[f"_r02_noparse_{col}"],
            campo=col,
            regla="R02",
            tipo_evento="defecto_parseo",
            accion="anular_no_convertible",
            motivo="Cadena no convertible a número según contrato; se conserva raw y queda NA tipado",
            val_orig=df[f"{col}_raw"],
            val_prep=pd.Series("", index=df.index, dtype="string"),
        )

    # R03: fechas formato alternativo válido, fechas imposibles, ventana lote, orden temporal
    for col in COLS_FECHA:
        agregar_evento(
            df[f"_r03_alt_{col}"],
            campo=col,
            regla="R03",
            tipo_evento="correccion_formato",
            accion="parsear_fecha_ddmmyyyy_utc",
            motivo="Fecha en formato dd/mm/YYYY HH:MM:SS interpretada como UTC según metadatos",
            val_orig=df[f"{col}_raw"],
            val_prep=df[col].dt.strftime(FORMATO_ISO).astype("string"),
        )
        agregar_evento(
            df[f"_r03_invalida_{col}"],
            campo=col,
            regla="R03",
            tipo_evento="defecto_parseo",
            accion="anular_fecha_invalida",
            motivo="Fecha imposible o formato UTC no válido; no se reconstruye sin evidencia",
            val_orig=df[f"{col}_raw"],
            val_prep=pd.Series("", index=df.index, dtype="string"),
        )

    agregar_evento(
        df["_r03_fuera_ventana_lote"],
        campo="fecha",
        regla="R03",
        tipo_evento="defecto_temporal",
        accion="marcar_fuera_periodo_lote",
        motivo="Fecha de negocio fuera de la ventana UTC del lote",
        val_orig=df["fecha_raw"],
        val_prep=df["fecha"].dt.strftime(FORMATO_ISO).astype("string"),
    )
    agregar_evento(
        df["_r03_carga_antes_evento"],
        campo="cargado_en",
        regla="R03",
        tipo_evento="defecto_temporal",
        accion="marcar_carga_anterior_evento",
        motivo="Primera carga (cargado_en) anterior a la fecha de negocio (demora negativa)",
        val_orig=df["cargado_en_raw"],
        val_prep=df["cargado_en"].dt.strftime(FORMATO_ISO).astype("string"),
    )
    agregar_evento(
        df["_r03_carga_despues_corte"],
        campo="cargado_en",
        regla="R03",
        tipo_evento="defecto_temporal",
        accion="marcar_carga_posterior_corte",
        motivo="Primera carga (cargado_en) posterior al corte UTC declarado del lote",
        val_orig=df["cargado_en_raw"],
        val_prep=df["cargado_en"].dt.strftime(FORMATO_ISO).astype("string"),
    )

    # R05: conflictos de clave principal o clave de negocio validable -> cuarentena todas las variantes
    agregar_evento(
        df["_r05_conflicto_medicion_id"],
        campo="medicion_id",
        regla="R05",
        tipo_evento="cuarentena_clave",
        accion="enviar_a_cuarentena",
        motivo="Conflicto de medicion_id con valores distintos entre filas; no se elige la primera",
        val_orig=df["medicion_id_raw"],
        val_prep=df["medicion_id"],
    )
    agregar_evento(
        df["_r05_conflicto_sector_hora"],
        campo="sector_id+fecha",
        regla="R05",
        tipo_evento="cuarentena_clave",
        accion="enviar_a_cuarentena",
        motivo="Conflicto de clave de negocio (sector_id válido + fecha válida) con múltiples lecturas",
        val_orig=(df["sector_id_raw"].fillna("") + "|" + df["fecha_raw"].fillna("")),
        val_prep=(df["sector_id"].fillna("") + "|" + df["fecha"].dt.strftime(FORMATO_ISO).fillna("")),
    )

    # R06: nulo original en campos críticos (separado de no parseable en R02/R03)
    for col in df.attrs.get("campos_criticos", ()):
        col_flag = f"_r06_nulo_orig_{col}"
        if col_flag in df.columns:
            agregar_evento(
                df[col_flag],
                campo=col,
                regla="R06",
                tipo_evento="nulo_original",
                accion="conservar_nulo_sin_imputar",
                motivo="Campo crítico vacío en origen; no se rellena con cero ni se imputa",
                val_orig=pd.Series("", index=df.index, dtype="string"),
                val_prep=pd.Series("", index=df.index, dtype="string"),
            )

    # R07: normalización y validación de dominios
    agregar_evento(
        df["_r07_modo_normalizado"],
        campo="modo_operacion",
        regla="R07",
        tipo_evento="correccion_formato",
        accion="normalizar_texto_categoria",
        motivo="Normalización de espacios y mayúsculas hacia dominio canónico",
        val_orig=df["modo_operacion_raw"],
        val_prep=df["modo_operacion"],
    )
    agregar_evento(
        df["_r07_modo_fuera_dominio"],
        campo="modo_operacion",
        regla="R07",
        tipo_evento="defecto_dominio",
        accion="marcar_dominio_invalido",
        motivo="modo_operacion fuera del dominio {normal, mantenimiento} tras normalizar",
        val_orig=df["modo_operacion_raw"],
        val_prep=df["modo_operacion"],
    )
    agregar_evento(
        df["_r07_sector_fuera_catalogo"],
        campo="sector_id",
        regla="R07",
        tipo_evento="defecto_dominio",
        accion="marcar_sector_invalido",
        motivo="sector_id ausente del catálogo de sectores",
        val_orig=df["sector_id_raw"],
        val_prep=df["sector_id"],
    )

    # R09: unidad_volumen y conversión L -> m3 en ambos volúmenes
    agregar_evento(
        df["_r09_unidad_normalizada"],
        campo="unidad_volumen",
        regla="R09",
        tipo_evento="correccion_formato",
        accion="normalizar_unidad_volumen",
        motivo="Normalización inequívoca de espacios/mayúsculas en unidad_volumen",
        val_orig=df["unidad_volumen_raw"],
        val_prep=df["unidad_volumen"],
    )
    agregar_evento(
        df["_r09_convertido_L_a_m3"] & df["volumen_entrada"].notna(),
        campo="volumen_entrada",
        regla="R09",
        tipo_evento="correccion_unidad",
        accion="convertir_L_a_m3",
        motivo="Conversión de volumen_entrada desde L a m3 dividiendo por 1000",
        val_orig=(df["volumen_entrada_raw"].fillna("") + " L"),
        val_prep=df["volumen_entrada_m3"].astype("string"),
    )
    agregar_evento(
        df["_r09_convertido_L_a_m3"] & df["volumen_salida"].notna(),
        campo="volumen_salida",
        regla="R09",
        tipo_evento="correccion_unidad",
        accion="convertir_L_a_m3",
        motivo="Conversión de volumen_salida desde L a m3 dividiendo por 1000",
        val_orig=(df["volumen_salida_raw"].fillna("") + " L"),
        val_prep=df["volumen_salida_m3"].astype("string"),
    )
    agregar_evento(
        df["_r09_unidad_invalida"],
        campo="unidad_volumen",
        regla="R09",
        tipo_evento="defecto_dominio",
        accion="sin_conversion_unidad_desconocida",
        motivo="unidad_volumen fuera de {m3, L}; no hay conversión válida a m3",
        val_orig=df["unidad_volumen_raw"],
        val_prep=pd.Series("", index=df.index, dtype="string"),
    )

    # R10: rangos físicos
    for col, col_m3 in (
        ("volumen_entrada", "volumen_entrada_m3"),
        ("volumen_salida", "volumen_salida_m3"),
        ("presion_bar", "presion_bar"),
        ("energia_kwh", "energia_kwh"),
    ):
        agregar_evento(
            df[f"_r10_negativo_{col}"],
            campo=col,
            regla="R10",
            tipo_evento="defecto_rango",
            accion="marcar_valor_negativo",
            motivo=f"{col} menor que cero; no se recorta ni se fuerza a cero",
            val_orig=df[f"{col}_raw"],
            val_prep=df[col_m3].astype("string") if col_m3 in df.columns else df[col].astype("string"),
        )

    agregar_evento(
        df["_r10_minutos_fuera_rango"],
        campo="minutos_interrupcion",
        regla="R10",
        tipo_evento="defecto_rango",
        accion="marcar_minutos_fuera_0_60",
        motivo="minutos_interrupcion fuera del intervalo [0, 60]; no se recorta a 60",
        val_orig=df["minutos_interrupcion_raw"],
        val_prep=df["minutos_interrupcion"].astype("string"),
    )
    agregar_evento(
        df["_alerta_salida_supera_entrada"],
        campo="volumen_salida",
        regla="R10",
        tipo_evento="alerta_coherencia",
        accion="marcar_salida_mayor_entrada",
        motivo="volumen_salida_m3 supera volumen_entrada_m3; incoherencia marcada sin forzar balance a cero",
        val_orig=df["volumen_salida_raw"],
        val_prep=df["volumen_salida_m3"].astype("string"),
    )

    if eventos:
        df_eventos = pd.concat(eventos, ignore_index=True)
    else:
        df_eventos = pd.DataFrame(columns=[
            "id_registro", "id_trazable", "lote", "campo", "valor_original",
            "valor_preparado", "regla", "tipo_evento", "motivo", "accion", "fecha_ejecucion",
        ])

    bitacora = df_eventos.loc[:, list(COLUMNAS_PLANTILLA_BITACORA)].copy()
    return df_eventos, bitacora


def ejecutar_limpieza(
    raiz_datos: str | Path | None = None,
    *,
    crudo: pd.DataFrame | None = None,
    reporte_r01: pd.DataFrame | None = None,
    metadatos: Mapping[str, Any] | None = None,
    sectores_validos: Sequence[str] | frozenset[str] | None = None,
    verificar_hashes: bool = True,
    estricto_hashes: bool = False,
    evaluaciones_externas: Mapping[str, tuple[pd.Series, pd.Series] | pd.Series] | None = None,
    fecha_ejecucion: str | None = None,
) -> ResultadoLimpieza:
    """Ejecuta los controles R01–R07, R09 y R10 sobre los tres lotes (o un `crudo` dado).

    Conserva todas las filas deduplicadas (incluso inválidas) con columnas `*_raw`,
    flags persistentes `_r02_*`…`_r10_*`, claves de enlace (`sector_id_enlace`,
    `fecha_hora_utc_enlace`, `mes_utc_enlace`) cuando sean rescatables para que José
    distinga observada inválida de ausente en el calendario, y separa correcciones,
    cuarentena y máscaras de políticas (sin fijar unilateralmente A ni B).
    """
    raiz = resolver_raiz_datos(raiz_datos)
    meta = dict(metadatos) if metadatos is not None else cargar_metadatos(raiz)
    ts_ejecucion = fecha_ejecucion or datetime.now(timezone.utc).strftime(FORMATO_ISO)

    if verificar_hashes and crudo is None:
        integridad = verificar_integridad_metadatos(raiz, meta, estricto=estricto_hashes)
    else:
        integridad = pd.DataFrame()

    if crudo is None:
        crudo_df, rep_r01 = cargar_lotes_crudos(raiz, metadatos=meta)
    else:
        crudo_df = crudo.copy()
        faltantes = [col for col in COLS_NEGOCIO if col not in crudo_df]
        for col in faltantes:
            crudo_df[col] = pd.Series(pd.NA, index=crudo_df.index, dtype="string")
        for col_req, default_val in (
            ("lote", "base"),
            ("corte_lote", CORTE_LOTE_DEFAULT_UTC["base"]),
            ("archivo_origen", "memoria"),
        ):
            if col_req not in crudo_df.columns:
                crudo_df[col_req] = pd.Series(default_val, index=crudo_df.index, dtype="string")
        if "fila_origen" not in crudo_df.columns:
            crudo_df["fila_origen"] = np.arange(1, len(crudo_df) + 1, dtype=np.int64)
        if "id_trazable" not in crudo_df.columns:
            crudo_df["id_trazable"] = (
                crudo_df["lote"].astype("string")
                + ":"
                + crudo_df["fila_origen"].astype("string")
                + ":"
                + crudo_df["medicion_id"].fillna("SIN_ID").astype("string")
            ).astype("string")
        if "_r01_falla_esquema" not in crudo_df.columns:
            crudo_df["_r01_falla_esquema"] = bool(faltantes)
        if "_r01_columnas_extra_json" not in crudo_df.columns:
            crudo_df["_r01_columnas_extra_json"] = pd.Series(pd.NA, index=crudo_df.index, dtype="string")
        rep_r01 = reporte_r01.copy() if reporte_r01 is not None else pd.DataFrame([{
            "regla_id": "R01",
            "lote": "memoria",
            "archivo_origen": "memoria",
            "archivo_ausente": False,
            "sha256_ok": True,
            "filas_esperadas": len(crudo_df),
            "filas_recibidas": len(crudo_df),
            "columnas_esperadas": len(COLS_NEGOCIO),
            "columnas_recibidas": len(COLS_NEGOCIO) - len(faltantes),
            "columnas_faltantes": ";".join(faltantes),
            "columnas_inesperadas": "",
            "orden_columnas_exacto": not faltantes,
            "cumple_r01": not faltantes,
        }])

    if sectores_validos is None:
        cat_sectores = cargar_sectores_catalogo(raiz)
    else:
        cat_sectores = frozenset(sectores_validos)

    campos_criticos = tuple(meta.get("critical", [
        "medicion_id", "fecha", "sector_id", "volumen_entrada", "volumen_salida",
        "unidad_volumen", "energia_kwh", "minutos_interrupcion", "presion_bar",
    ]))

    # R04: Deduplicar copias exactas por las 11 columnas originales de negocio
    dedup, copias_retiradas, _ = deduplicar_copias_exactas(crudo_df, COLS_NEGOCIO)
    df = dedup.copy()
    df.attrs["campos_criticos"] = campos_criticos

    # Preservar valores crudos de las 11 columnas originales
    for col in COLS_NEGOCIO:
        df[f"{col}_raw"] = df[col].astype("string")

    # Identificadores básicos normalizados sin perder _raw
    df["medicion_id"] = df["medicion_id_raw"].str.strip()
    df["medicion_id"] = df["medicion_id"].where(df["medicion_id"].ne(""), pd.NA)
    df["sector_id"] = df["sector_id_raw"].str.strip()
    df["sector_id"] = df["sector_id"].where(df["sector_id"].ne(""), pd.NA)

    # R06: distinguir nulo original vs valor informado (antes de parsear)
    for col in COLS_NEGOCIO:
        raw_s = df[f"{col}_raw"]
        es_nulo_orig = raw_s.isna() | raw_s.str.strip().eq("")
        df[f"_r06_nulo_orig_{col}"] = es_nulo_orig.fillna(True).astype(bool)

    # R02: parseo numérico punto o coma decimal y texto inválido
    any_coma = pd.Series(False, index=df.index)
    any_noparse_num = pd.Series(False, index=df.index)
    eval_r02 = pd.Series(False, index=df.index)
    for col in COLS_NUMERICAS:
        vals, es_coma, no_parse = parsear_numero_contrato(df[f"{col}_raw"])
        # Distinguir nulo original (R06) de cadena no parseable (R02):
        # si era vacío en origen, cuenta en R06 y no como cadena inválida de R02.
        no_nulo_orig = ~df[f"_r06_nulo_orig_{col}"]
        no_parse_efectivo = no_parse & no_nulo_orig
        df[col] = vals
        df[f"_r02_coma_{col}"] = es_coma
        df[f"_r02_noparse_{col}"] = no_parse_efectivo
        any_coma |= es_coma
        any_noparse_num |= no_parse_efectivo
        eval_r02 |= no_nulo_orig
    df["_r02_coma_decimal"] = any_coma
    df["_r02_numero_no_parseable"] = any_noparse_num

    # R03: fechas UTC, ventana de lote y orden fecha <= cargado_en <= corte_lote
    for col in COLS_FECHA:
        ts, es_alt, es_inv = parsear_fecha_utc_contrato(df[f"{col}_raw"])
        no_nulo_orig = ~df[f"_r06_nulo_orig_{col}"]
        es_inv_efectivo = es_inv & no_nulo_orig
        df[col] = ts
        df[f"_r03_alt_{col}"] = es_alt
        df[f"_r03_invalida_{col}"] = es_inv_efectivo

    corte_ts = pd.to_datetime(df["corte_lote"], format="ISO8601", utc=True, errors="coerce")
    df["corte_lote_utc"] = corte_ts

    fuera_ventana = pd.Series(False, index=df.index)
    for lote_k, (ini_s, fin_s) in VENTANA_LOTE_UTC.items():
        en_lote = df["lote"].eq(lote_k) & df["fecha"].notna()
        if bool(en_lote.any()):
            ini_ts = pd.Timestamp(ini_s)
            fin_ts = pd.Timestamp(fin_s)
            fuera_ventana |= en_lote & ((df["fecha"] < ini_ts) | (df["fecha"] >= fin_ts))
    df["_r03_fuera_ventana_lote"] = fuera_ventana

    pares_fecha_validos = df["fecha"].notna() & df["cargado_en"].notna()
    demora_h = (df["cargado_en"] - df["fecha"]).dt.total_seconds() / 3600.0
    df["latencia_horas"] = pd.Series(demora_h, index=df.index, dtype="Float64")
    df["_r03_carga_antes_evento"] = pares_fecha_validos & (demora_h < 0)
    df["_r03_carga_despues_corte"] = (
        df["cargado_en"].notna() & corte_ts.notna() & (df["cargado_en"] > corte_ts)
    )
    df["_r03_falla"] = (
        df["_r03_invalida_fecha"]
        | df["_r03_invalida_cargado_en"]
        | df["_r03_fuera_ventana_lote"]
        | df["_r03_carga_antes_evento"]
        | df["_r03_carga_despues_corte"]
    )

    # R07: normalización y validación contra dominios del diccionario
    modo_raw = df["modo_operacion_raw"]
    modo_no_nulo = ~df["_r06_nulo_orig_modo_operacion"]
    modo_norm = modo_raw.str.strip().str.lower()
    modo_norm = modo_norm.where(modo_no_nulo, pd.NA)
    df["modo_operacion"] = modo_norm
    df["_r07_modo_normalizado"] = (
        modo_no_nulo
        & modo_norm.isin(DOMINIO_MODO_OPERACION)
        & (modo_raw != modo_norm)
    ).fillna(False).astype(bool)
    df["_r07_modo_fuera_dominio"] = (
        modo_no_nulo & ~modo_norm.isin(DOMINIO_MODO_OPERACION)
    ).fillna(False).astype(bool)

    sector_no_nulo = ~df["_r06_nulo_orig_sector_id"]
    if cat_sectores:
        df["_r07_sector_fuera_catalogo"] = (
            sector_no_nulo & ~df["sector_id"].isin(cat_sectores)
        ).fillna(False).astype(bool)
    else:
        # Fallback sintáctico A-S00..A-S29 solo si no hubiera catálogo disponible
        df["_r07_sector_fuera_catalogo"] = (
            sector_no_nulo & ~df["sector_id"].str.match(r"^A-S(?:[01]\d|2[0-9])$", na=False)
        ).fillna(False).astype(bool)
    df["_r07_sector_normalizado"] = (
        sector_no_nulo
        & ~df["_r07_sector_fuera_catalogo"]
        & (df["sector_id_raw"] != df["sector_id"])
    ).fillna(False).astype(bool)

    # R09: unidad_volumen en {m3, L} y conversión de ambos volúmenes a m3
    uni_raw = df["unidad_volumen_raw"]
    uni_no_nulo = ~df["_r06_nulo_orig_unidad_volumen"]
    uni_strip = uni_raw.str.strip()
    mapa_unidad_canonica = {"m3": "m3", "M3": "m3", "l": "L", "L": "L"}
    uni_canon = uni_strip.map(lambda x: mapa_unidad_canonica.get(x, x) if pd.notna(x) else pd.NA).astype("string")
    uni_canon = uni_canon.where(uni_no_nulo, pd.NA)
    df["unidad_volumen"] = uni_canon
    df["_r09_unidad_normalizada"] = (
        uni_no_nulo
        & uni_canon.isin(DOMINIO_UNIDAD_VOLUMEN)
        & (uni_raw != uni_canon)
    ).fillna(False).astype(bool)
    df["_r09_unidad_invalida"] = (
        uni_no_nulo & ~uni_canon.isin(DOMINIO_UNIDAD_VOLUMEN)
    ).fillna(False).astype(bool)
    df["_r09_convertido_L_a_m3"] = uni_canon.eq("L").fillna(False).astype(bool)

    factor_m3 = uni_canon.map({"m3": 1.0, "L": 0.001}).astype("Float64")
    df["volumen_entrada_m3"] = (df["volumen_entrada"] * factor_m3).astype("Float64")
    df["volumen_salida_m3"] = (df["volumen_salida"] * factor_m3).astype("Float64")

    # R10: rangos y coherencias sin forzar balances a cero
    df["_r10_negativo_volumen_entrada"] = (df["volumen_entrada"].notna() & (df["volumen_entrada"] < 0)).fillna(False).astype(bool)
    df["_r10_negativo_volumen_salida"] = (df["volumen_salida"].notna() & (df["volumen_salida"] < 0)).fillna(False).astype(bool)
    df["_r10_negativo_presion_bar"] = (df["presion_bar"].notna() & (df["presion_bar"] < 0)).fillna(False).astype(bool)
    df["_r10_negativo_energia_kwh"] = (df["energia_kwh"].notna() & (df["energia_kwh"] < 0)).fillna(False).astype(bool)
    df["_r10_minutos_fuera_rango"] = (
        df["minutos_interrupcion"].notna()
        & ((df["minutos_interrupcion"] < 0) | (df["minutos_interrupcion"] > 60))
    ).fillna(False).astype(bool)

    ambos_vol_positivos = (
        df["volumen_entrada_m3"].notna()
        & df["volumen_salida_m3"].notna()
        & (df["volumen_entrada_m3"] >= 0)
        & (df["volumen_salida_m3"] >= 0)
    )
    df["_alerta_salida_supera_entrada"] = (
        ambos_vol_positivos & (df["volumen_salida_m3"] > df["volumen_entrada_m3"])
    ).fillna(False).astype(bool)
    df["_r10_falla_rango"] = (
        df["_r10_negativo_volumen_entrada"]
        | df["_r10_negativo_volumen_salida"]
        | df["_r10_negativo_presion_bar"]
        | df["_r10_negativo_energia_kwh"]
        | df["_r10_minutos_fuera_rango"]
    )

    # Claves de enlace rescatables para que José distinga observada inválida de ausente en el calendario
    sector_valido = sector_no_nulo & ~df["_r07_sector_fuera_catalogo"]
    fecha_alineada_hora = (
        df["fecha"].notna()
        & (df["fecha"].dt.minute == 0)
        & (df["fecha"].dt.second == 0)
        & (df["fecha"].dt.microsecond == 0)
    )
    df["sector_id_enlace"] = df["sector_id"].where(sector_valido, pd.NA).astype("string")
    df["fecha_hora_utc_enlace"] = df["fecha"].where(df["fecha"].notna())
    df["mes_utc_enlace"] = df["fecha"].dt.strftime("%Y-%m").astype("string")
    df["_enlace_calendario_disponible"] = (sector_valido & fecha_alineada_hora).fillna(False).astype(bool)

    # R05: Conflictos de clave principal (medicion_id) o clave de negocio validable (sector_id + fecha)
    # Tras retirar copias exactas (R04), cualquier repetición de medicion_id no nulo tiene contenido distinto.
    # Se marcan TODAS las filas involucradas (keep=False) para cuarentena; ninguna política elige la primera.
    med_no_nulo = df["medicion_id"].notna()
    conflicto_pk = pd.Series(False, index=df.index)
    if bool(med_no_nulo.any()):
        conflicto_pk.loc[med_no_nulo] = df.loc[med_no_nulo, "medicion_id"].duplicated(keep=False)
    df["_r05_conflicto_medicion_id"] = conflicto_pk.astype(bool)

    # Clave de negocio validable: sector válido del catálogo + fecha UTC válida.
    # Nota: se separa de R11 (que integra José sobre alineación horaria, sectores inválidos y grilla esperada).
    par_negocio_validable = sector_valido & df["fecha"].notna()
    conflicto_sh = pd.Series(False, index=df.index)
    if bool(par_negocio_validable.any()):
        conflicto_sh.loc[par_negocio_validable] = df.loc[
            par_negocio_validable, ["sector_id", "fecha"]
        ].duplicated(keep=False)
    df["_r05_conflicto_sector_hora"] = conflicto_sh.astype(bool)
    df["_en_cuarentena"] = df["_r05_conflicto_medicion_id"] | df["_r05_conflicto_sector_hora"]

    # Resumen R06 por fila: algún campo crítico nulo en origen
    cols_crit_presentes = [f"_r06_nulo_orig_{c}" for c in campos_criticos if f"_r06_nulo_orig_{c}" in df.columns]
    df["_r06_nulo_critico_origen"] = (
        df[cols_crit_presentes].any(axis=1) if cols_crit_presentes else pd.Series(False, index=df.index)
    )

    # Motivos de defecto y cuarentena auditables por fila
    df["tiene_correccion_formato_o_unidad"] = (
        df["_r02_coma_decimal"]
        | df["_r03_alt_fecha"]
        | df["_r03_alt_cargado_en"]
        | df["_r07_modo_normalizado"]
        | df["_r07_sector_normalizado"]
        | df["_r09_unidad_normalizada"]
        | df["_r09_convertido_L_a_m3"]
    )

    # Construir diccionario de evaluaciones por regla: {regla_id: (falla, evaluada)} sobre filas deduplicadas
    todas = pd.Series(True, index=df.index)
    ev: dict[str, tuple[pd.Series, pd.Series]] = {
        "R01": (df["_r01_falla_esquema"].astype(bool), todas),
        "R02": (df["_r02_numero_no_parseable"].astype(bool), eval_r02.astype(bool)),
        "R03": (
            df["_r03_falla"].astype(bool),
            (~df["_r06_nulo_orig_fecha"] | ~df["_r06_nulo_orig_cargado_en"]).astype(bool),
        ),
        # R05 sobre filas deduplicadas: evalúa filas con medicion_id no nulo o sector+fecha validable
        "R05": (
            df["_en_cuarentena"].astype(bool),
            (med_no_nulo | par_negocio_validable).astype(bool),
        ),
        "R06": (df["_r06_nulo_critico_origen"].astype(bool), todas),
        "R07": (
            (df["_r07_modo_fuera_dominio"] | df["_r07_sector_fuera_catalogo"]).astype(bool),
            (modo_no_nulo | sector_no_nulo).astype(bool),
        ),
        "R09": (df["_r09_unidad_invalida"].astype(bool), uni_no_nulo.astype(bool)),
        "R10": (
            df["_r10_falla_rango"].astype(bool),
            (
                df["volumen_entrada"].notna()
                | df["volumen_salida"].notna()
                | df["presion_bar"].notna()
                | df["energia_kwh"].notna()
                | df["minutos_interrupcion"].notna()
            ).astype(bool),
        ),
    }

    # Integrar resultados externos de R08, R11 o R12 cuando José los provea (nunca inventarlos)
    if evaluaciones_externas is not None:
        ev = integrar_alertas_externas(df, ev, evaluaciones_externas)

    # Columna consolidada de reglas fallidas por registro deduplicado
    reglas_fallidas = pd.Series("", index=df.index, dtype="string")
    for r_id, (m_falla, _) in sorted(ev.items()):
        reglas_fallidas.loc[m_falla] += f"{r_id};"
    df["reglas_fallidas"] = reglas_fallidas.str.rstrip(";")

    # Cuarentena conserva el registro completo y todos sus motivos
    cuarentena = df.loc[df["_en_cuarentena"]].copy()
    if not cuarentena.empty:
        motivos_q = np.where(
            cuarentena["_r05_conflicto_medicion_id"] & cuarentena["_r05_conflicto_sector_hora"],
            "R05:conflicto_medicion_id;R05:conflicto_sector_hora",
            np.where(
                cuarentena["_r05_conflicto_medicion_id"],
                "R05:conflicto_medicion_id",
                "R05:conflicto_sector_hora",
            ),
        )
        cuarentena["motivos_cuarentena"] = pd.Series(motivos_q, index=cuarentena.index, dtype="string")
    else:
        cuarentena["motivos_cuarentena"] = pd.Series(dtype="string")
    cuarentena = cuarentena.reset_index(drop=True)

    eventos_campo, bitacora = _construir_eventos_y_bitacora(
        df=df,
        copias_retiradas=copias_retiradas,
        reporte_r01=rep_r01,
        fecha_ejecucion=ts_ejecucion,
    )

    return ResultadoLimpieza(
        crudo=crudo_df,
        deduplicado=df,
        copias_retiradas=copias_retiradas,
        cuarentena=cuarentena,
        reporte_r01=rep_r01,
        integridad_archivos=integridad,
        eventos_campo=eventos_campo,
        bitacora=bitacora,
        evaluaciones_reglas=ev,
        metadatos=meta,
        sectores_validos=cat_sectores,
    )


def integrar_alertas_externas(
    deduplicado: pd.DataFrame,
    evaluaciones_reglas: Mapping[str, tuple[pd.Series, pd.Series]],
    evaluaciones_externas: Mapping[str, tuple[pd.Series, pd.Series] | pd.Series],
) -> dict[str, tuple[pd.Series, pd.Series]]:
    """Incorpora evaluaciones reales de R08, R11 o R12 entregadas por José sin inventar valores.

    Acepta para cada regla `(serie_falla, serie_evaluada)` o solo `serie_falla` (en cuyo caso
    `serie_evaluada` son las filas donde `serie_falla` no es nula). Si la regla marca conflicto
    de cuarentena en `R08` o `R11`, no sobrescribe `_en_cuarentena` salvo que el integrador lo pida.
    """
    salida = {k: (f.copy(), e.copy()) for k, (f, e) in evaluaciones_reglas.items()}
    idx = deduplicado.index
    for regla_id, valor in evaluaciones_externas.items():
        if isinstance(valor, tuple):
            falla_raw, eval_raw = valor
            falla = falla_raw.reindex(idx).fillna(False).astype(bool)
            evaluada = eval_raw.reindex(idx).fillna(False).astype(bool)
        else:
            s = valor.reindex(idx)
            evaluada = s.notna().astype(bool)
            falla = s.fillna(False).astype(bool)
        salida[str(regla_id)] = (falla, evaluada)
        col_ext = f"_ext_{str(regla_id).lower()}_falla"
        deduplicado[col_ext] = falla
    return salida


def evaluar_elegibilidad_politicas(
    deduplicado: pd.DataFrame,
    evaluaciones_reglas: Mapping[str, tuple[pd.Series, pd.Series]] | None = None,
    *,
    reglas_criticas_a: Sequence[str] | None = None,
    mascara_elegible_a: pd.Series | None = None,
    reglas_por_kpi_b: Mapping[str, Sequence[str]] | None = None,
    mascaras_elegibles_b: Mapping[str, pd.Series] | None = None,
) -> pd.DataFrame:
    """Aplica las reglas y máscaras acordadas a la población deduplicada.

    A usa un conjunto común. B usa las reglas y relaciones de cada indicador.
    Las máscaras deben estar indexadas como la tabla deduplicada. Los conflictos
    en cuarentena quedan excluidos en ambas políticas.
    """
    idx = deduplicado.index
    ev = evaluaciones_reglas if evaluaciones_reglas is not None else {}
    cuarentena = deduplicado["_en_cuarentena"].fillna(False).astype(bool)
    res = deduplicado[["id_trazable", "medicion_id", "lote"]].copy()
    res["en_cuarentena"] = cuarentena

    def agregar(politica: str, reglas: Sequence[str], mascara: pd.Series | None) -> None:
        motivos = pd.Series("", index=idx, dtype="string")
        motivos.loc[cuarentena] = "CUARENTENA;"
        for regla in reglas:
            falla = ev[regla][0].reindex(idx).fillna(False).astype(bool)
            motivos.loc[falla] += f"{regla};"
        if mascara is not None:
            excluida = ~mascara.reindex(idx).fillna(False).astype(bool)
            motivos.loc[excluida] += f"MASCARA_{politica};"
        elegible = motivos.eq("")
        res[f"elegible_{politica}"] = elegible.astype("boolean")
        res[f"excluida_politica_{politica}"] = (~elegible & ~cuarentena).astype("boolean")
        res[f"motivo_exclusion_{politica}"] = motivos.str.rstrip(";")

    if reglas_criticas_a is not None or mascara_elegible_a is not None:
        agregar("A", reglas_criticas_a or (), mascara_elegible_a)
    else:
        res["elegible_A"] = pd.Series(pd.NA, index=idx, dtype="boolean")
        res["excluida_politica_A"] = pd.Series(pd.NA, index=idx, dtype="boolean")
        res["motivo_exclusion_A"] = pd.Series(pd.NA, index=idx, dtype="string")

    reglas_b = reglas_por_kpi_b or {}
    mascaras_b = mascaras_elegibles_b or {}
    for kpi in dict.fromkeys([*reglas_b, *mascaras_b]):
        agregar(f"B_{kpi}", reglas_b.get(kpi, ()), mascaras_b.get(kpi))

    return res


def resumen_conciliacion_limpieza(resultado: ResultadoLimpieza) -> dict[str, Any]:
    """Devuelve contadores auditables clave del proceso de limpieza."""
    df = resultado.deduplicado
    pares_validos = df["fecha"].notna() & df["cargado_en"].notna()
    cargas_antes = pares_validos & (df["latencia_horas"] < 0)
    return {
        "filas_recibidas": int(len(resultado.crudo)),
        "copias_exactas_retiradas": int(len(resultado.copias_retiradas)),
        "filas_deduplicadas": int(len(df)),
        "pares_fecha_carga_interpretables": int(pares_validos.sum()),
        "cargas_antes_del_evento": int(cargas_antes.sum()),
        "conflictos_medicion_id_tras_copias": int(df["_r05_conflicto_medicion_id"].sum()) if not df.empty else 0,
        "conflictos_sector_hora_validable": int(df["_r05_conflicto_sector_hora"].sum()) if not df.empty else 0,
        "filas_en_cuarentena": int(len(resultado.cuarentena)),
    }


def exportar_evidencia_limpieza(
    resultado: ResultadoLimpieza,
    directorio_salida: str | Path,
    *,
    incluir_deduplicado: bool = False,
) -> dict[str, Path]:
    """Escribe tablas de evidencia de limpieza sobrescribiendo archivos previos sin anexar."""
    out_dir = Path(directorio_salida)
    out_dir.mkdir(parents=True, exist_ok=True)

    rutas: dict[str, Path] = {
        "reporte_r01": out_dir / "reporte_r01.csv",
        "copias_retiradas": out_dir / "copias_retiradas_r04.csv",
        "cuarentena": out_dir / "cuarentena.csv",
        "bitacora": out_dir / "bitacora.csv",
        "resumen_limpieza": out_dir / "resumen_limpieza.json",
    }
    resultado.reporte_r01.to_csv(rutas["reporte_r01"], index=False, mode="w", encoding="utf-8")
    resultado.copias_retiradas.to_csv(rutas["copias_retiradas"], index=False, mode="w", encoding="utf-8")
    resultado.cuarentena.to_csv(rutas["cuarentena"], index=False, mode="w", encoding="utf-8")
    resultado.bitacora.to_csv(rutas["bitacora"], index=False, mode="w", encoding="utf-8")
    rutas["resumen_limpieza"].write_text(
        json.dumps(resumen_conciliacion_limpieza(resultado), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    if incluir_deduplicado:
        p_dedup = out_dir / "telemetria_deduplicada.csv"
        resultado.deduplicado.to_csv(p_dedup, index=False, mode="w", encoding="utf-8")
        rutas["telemetria_deduplicada"] = p_dedup
    return rutas


def _cli() -> int:
    parser = argparse.ArgumentParser(
        description="Ejecuta limpieza reproducible de telemetría Aguas Andinas (R01-R07, R09, R10)."
    )
    parser.add_argument(
        "--raiz-datos",
        type=Path,
        default=RAIZ_DATOS_DEFAULT,
        help="Ruta a 04_Aguas_Andinas_alumnos (contiene metadatos.json y datos/).",
    )
    parser.add_argument(
        "--salida",
        type=Path,
        default=None,
        help="Directorio opcional para escribir bitácora, cuarentena y resumen (ej. /private/tmp/e2_out).",
    )
    parser.add_argument(
        "--incluir-deduplicado",
        action="store_true",
        help="Si se indica junto con --salida, escribe también telemetria_deduplicada.csv.",
    )
    args = parser.parse_args()

    res = ejecutar_limpieza(args.raiz_datos, estricto_hashes=True)
    resumen = resumen_conciliacion_limpieza(res)
    print(json.dumps(resumen, indent=2, ensure_ascii=False))
    if args.salida is not None:
        exportar_evidencia_limpieza(res, args.salida, incluir_deduplicado=args.incluir_deduplicado)
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
