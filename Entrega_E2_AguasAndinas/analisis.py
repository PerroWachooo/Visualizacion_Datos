"""Análisis estadístico, descomposición de costos y priorización (parte de Sepu, E2).

Consume exclusivamente las tablas preparadas y las funciones compartidas de
`indicadores.py` para garantizar consistencia entre notebook, tablero y exportación.
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

from indicadores import UMBRAL_BAR, calcular_kpi

BASE = Path(__file__).resolve().parent


def cargar_insumos(salida: Path | str = BASE / "salidas") -> dict[str, pd.DataFrame]:
    """Carga las tablas preparadas y evidencias necesarias para el análisis."""
    salida = Path(salida)
    datos = salida / "datos"
    tablas = salida / "tablas"
    return {
        "calendario": pd.read_parquet(datos / "calendario_sector_hora.parquet"),
        "telemetria": pd.read_parquet(datos / "telemetria_preparada.parquet"),
        "kpi_por_periodo": pd.read_csv(datos / "kpi_por_periodo.csv"),
        "metas_tidy": pd.read_csv(datos / "metas_tidy.csv"),
        "comparacion_politicas": pd.read_csv(tablas / "comparacion_politicas.csv"),
        "matriz_reglas": pd.read_csv(tablas / "matriz_reglas.csv"),
        "recuperadas_B": pd.read_csv(tablas / "recuperadas_B.csv"),
    }


def resumen_distribucion(serie: pd.Series) -> dict[str, float]:
    """Calcula tamaño de muestra, media, mediana y percentil 90 sobre valores válidos."""
    s = pd.to_numeric(serie, errors="coerce").dropna()
    if s.empty:
        return {"n": 0, "media": np.nan, "mediana": np.nan, "p90": np.nan}
    return {
        "n": int(s.size),
        "media": float(s.mean()),
        "mediana": float(s.median()),
        "p90": float(s.quantile(0.90)),
    }


def analizar_continuidad_semanal(
    kpis: pd.DataFrame, politica: str = "B"
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Análisis 1: continuidad y cobertura semanal por sector con límites 0 y 60 min."""
    sem = kpis.loc[
        (kpis["frecuencia"] == "semana")
        & (kpis["politica"] == politica)
        & (kpis["kpi"] == "continuidad")
    ].copy()
    sem["amplitud_limites_pp"] = sem["superior_pct"] - sem["inferior_pct"]
    sem["bajo_meta_99_5"] = sem["valor"] < 99.5

    resumen_sector = (
        sem.groupby("sector_id", as_index=False)
        .agg(
            semanas_evaluadas=("periodo", "count"),
            continuidad_media=("valor", "mean"),
            continuidad_mediana=("valor", "median"),
            continuidad_p90=("valor", lambda s: s.quantile(0.90)),
            cobertura_media_pct=("cobertura_pct", "mean"),
            cobertura_pond_media_pct=("cobertura_ponderada_pct", "mean"),
            inferior_medio_pct=("inferior_pct", "mean"),
            superior_medio_pct=("superior_pct", "mean"),
            amplitud_media_pp=("amplitud_limites_pp", "mean"),
            semanas_bajo_meta=("bajo_meta_99_5", "sum"),
        )
        .sort_values(["continuidad_media", "cobertura_media_pct"])
    )
    return sem, resumen_sector


def analizar_costo_y_descomposicion(
    calendario: pd.DataFrame,
    telemetria: pd.DataFrame,
    kpis: pd.DataFrame,
    politica: str = "B",
) -> dict[str, pd.DataFrame | dict[str, float]]:
    """Análisis 2: separa efecto de unidades, energía y tarifa; compara razón de sumas vs promedio."""
    col_elegible = f"elegible_{politica}_costo"
    sub = calendario.loc[calendario[col_elegible]].copy()

    razon_sumas = float(sub["costo_clp"].sum() / sub["volumen_salida_m3"].sum())
    prom_razon_horaria = float((sub["costo_clp"] / sub["volumen_salida_m3"]).mean())

    mensual = kpis.loc[
        (kpis["frecuencia"] == "mes")
        & (kpis["politica"] == politica)
        & (kpis["kpi"] == "costo")
        & (kpis["estado"] == "OK")
    ].copy()
    prom_razon_mensual_sector = float(mensual["valor"].mean())

    # Descomposición mensual (ago–dic 2025) agregada sobre todos los sectores
    agg_mes = calcular_kpi(
        calendario,
        politica=politica,
        periodo="mes",
        por_sector=False,
        desde="2025-08-01",
        hasta="2026-01-01",
    )
    piv = agg_mes.pivot(index="periodo", columns="kpi", values="valor")
    sums = (
        sub.groupby("mes", as_index=True)
        .agg(
            horas_validas=("costo_clp", "size"),
            energia_kwh=("energia_kwh", "sum"),
            salida_m3=("volumen_salida_m3", "sum"),
            costo_clp=("costo_clp", "sum"),
        )
    )
    sums["intensidad_kwh_m3"] = sums["energia_kwh"] / sums["salida_m3"]
    sums["tarifa_implicita_clp_kwh"] = sums["costo_clp"] / sums["energia_kwh"]
    sums["costo_razon_sumas_clp_m3"] = sums["costo_clp"] / sums["salida_m3"]
    sums["costo_prom_razon_horaria"] = (
        (sub["costo_clp"] / sub["volumen_salida_m3"]).groupby(sub["mes"]).mean()
    )
    sums["sesgo_promedio_vs_razon_clp_m3"] = (
        sums["costo_prom_razon_horaria"] - sums["costo_razon_sumas_clp_m3"]
    )
    if "costo" in piv.columns:
        sums["kpi_costo_oficial"] = piv["costo"]

    base_ago = sums.loc["2025-08"]
    sums["delta_costo_vs_ago_clp_m3"] = sums["costo_razon_sumas_clp_m3"] - base_ago["costo_razon_sumas_clp_m3"]
    sums["delta_costo_vs_ago_pct"] = 100.0 * sums["delta_costo_vs_ago_clp_m3"] / base_ago["costo_razon_sumas_clp_m3"]

    amp = telemetria.loc[telemetria["lote"] == "ampliacion"]
    unidades = (
        amp["unidad_volumen_raw"]
        .fillna("NULO")
        .value_counts()
        .rename_axis("unidad_origen")
        .reset_index(name="filas")
    )
    unidades["porcentaje"] = 100.0 * unidades["filas"] / len(amp)

    return {
        "comparacion_global": {
            "horas_validas": int(len(sub)),
            "razon_sumas_clp_m3": razon_sumas,
            "promedio_razones_horarias_clp_m3": prom_razon_horaria,
            "promedio_razones_sector_mes_clp_m3": prom_razon_mensual_sector,
            "sesgo_horario_clp_m3": prom_razon_horaria - razon_sumas,
            "sesgo_horario_pct": 100.0 * (prom_razon_horaria - razon_sumas) / razon_sumas,
        },
        "descomposicion_mensual": sums.reset_index(),
        "unidades_ampliacion": unidades,
    }


def analizar_presion_interrupciones(
    calendario: pd.DataFrame, politica: str = "B"
) -> dict[str, pd.DataFrame]:
    """Análisis 3: relación entre presión baja (< 2,5 bar) e interrupciones + mapa de ausencias."""
    ok = calendario.loc[
        calendario[f"elegible_{politica}_presion_baja"]
        & calendario[f"elegible_{politica}_continuidad"]
    ].copy()
    ok["grupo_presion"] = np.where(
        ok["presion_bar"] < UMBRAL_BAR,
        f"Presión baja (< {UMBRAL_BAR} bar)",
        f"Presión normal (>= {UMBRAL_BAR} bar)",
    )

    filas_grupo = []
    for grupo, sub in ok.groupby("grupo_presion"):
        stats = resumen_distribucion(sub["minutos_interrupcion"])
        filas_grupo.append(
            {
                "grupo_presion": grupo,
                **stats,
                "horas_con_interrupcion": int(sub["minutos_interrupcion"].gt(0).sum()),
                "pct_horas_con_interrupcion": 100.0 * sub["minutos_interrupcion"].gt(0).mean(),
            }
        )

    ausencias_lote = (
        calendario.groupby("lote", as_index=False)
        .agg(
            horas_esperadas=("fecha", "size"),
            horas_ausentes=("lecturas", lambda s: int(s.eq(0).sum())),
        )
    )
    ausencias_lote["ausencia_pct"] = (
        100.0 * ausencias_lote["horas_ausentes"] / ausencias_lote["horas_esperadas"]
    )

    ausencias_sector = (
        calendario.groupby("sector_id", as_index=False)
        .agg(
            horas_esperadas=("fecha", "size"),
            horas_ausentes=("lecturas", lambda s: int(s.eq(0).sum())),
            invalidas_continuidad=(f"estado_{politica}_continuidad", lambda s: int(s.eq("inválida").sum())),
        )
    )
    ausencias_sector["ausencia_pct"] = (
        100.0 * ausencias_sector["horas_ausentes"] / ausencias_sector["horas_esperadas"]
    )
    ausencias_sector = ausencias_sector.sort_values("ausencia_pct", ascending=False)

    return {
        "resumen_presion": pd.DataFrame(filas_grupo),
        "ausencias_lote": ausencias_lote,
        "ausencias_sector": ausencias_sector,
    }


def comparar_priorizacion(
    kpis: pd.DataFrame,
    umbral_cobertura_pct: float = 93.0,
) -> dict[str, pd.DataFrame]:
    """Análisis 4: compara dos criterios de priorización bajo A y B, con y sin umbral de cobertura."""
    tot = kpis.loc[kpis["frecuencia"] == "total"].copy()
    resultados = []

    for pol in ("A", "B"):
        sub = tot.loc[tot["politica"] == pol]
        val = sub.pivot(index="sector_id", columns="kpi", values="valor")
        cov = sub.pivot(index="sector_id", columns="kpi", values="cobertura_pct")
        df = val.join(cov[["continuidad", "diferencia", "costo"]], rsuffix="_cov")
        df["politica"] = pol

        # Criterio 1: menor continuidad observada
        c1_sin = df.sort_values("continuidad", ascending=True).head(3).index.tolist()
        df_c1_filt = df.loc[df["continuidad_cov"] >= umbral_cobertura_pct]
        c1_con = df_c1_filt.sort_values("continuidad", ascending=True).head(3).index.tolist()

        # Criterio 2: mayor exposición interrumpida (conexión-minuto)
        c2_sin = df.sort_values("exposicion", ascending=False).head(3).index.tolist()
        df_c2_filt = df.loc[df["continuidad_cov"] >= umbral_cobertura_pct]
        c2_con = df_c2_filt.sort_values("exposicion", ascending=False).head(3).index.tolist()

        for crit_nombre, sin_u, con_u in [
            ("C1: Menor continuidad observada", c1_sin, c1_con),
            ("C2: Mayor exposición interrumpida", c2_sin, c2_con),
        ]:
            resultados.append(
                {
                    "politica": pol,
                    "criterio": crit_nombre,
                    "umbral_cobertura_pct": umbral_cobertura_pct,
                    "top3_sin_umbral": ", ".join(sin_u),
                    "top3_con_umbral": ", ".join(con_u),
                    "cambia_ranking": sin_u != con_u,
                }
            )

    # Tabla completa de sectores en Política B para inspección detallada
    sub_b = tot.loc[tot["politica"] == "B"]
    tabla_b = sub_b.pivot(index="sector_id", columns="kpi", values="valor").join(
        sub_b.pivot(index="sector_id", columns="kpi", values="cobertura_pct")[["continuidad", "diferencia", "costo"]],
        rsuffix="_cov",
    )
    tabla_b["cumple_umbral_cov"] = tabla_b["continuidad_cov"] >= umbral_cobertura_pct

    return {
        "comparacion_rankings": pd.DataFrame(resultados),
        "tabla_sectores_B": tabla_b.sort_values("continuidad").reset_index(),
    }


def ejecutar_analisis_completo(salida: Path | str = BASE / "salidas") -> dict[str, object]:
    """Ejecuta los 4 análisis de Sepu sobre las tablas preparadas."""
    insumos = cargar_insumos(salida)
    cal = insumos["calendario"]
    tel = insumos["telemetria"]
    kpis = insumos["kpi_por_periodo"]

    sem, res_sector = analizar_continuidad_semanal(kpis, politica="B")
    costo = analizar_costo_y_descomposicion(cal, tel, kpis, politica="B")
    presion = analizar_presion_interrupciones(cal, politica="B")
    priorizacion = comparar_priorizacion(kpis, umbral_cobertura_pct=93.0)

    return {
        "semanal_B": sem,
        "resumen_sector_B": res_sector,
        "costo_B": costo,
        "presion_B": presion,
        "priorizacion": priorizacion,
        "comparacion_politicas": insumos["comparacion_politicas"],
        "recuperadas_B": insumos["recuperadas_B"],
    }


if __name__ == "__main__":
    res = ejecutar_analisis_completo()
    print("=== Top 5 sectores con menor continuidad media semanal (B) ===")
    print(res["resumen_sector_B"].head(5).round(2).to_string(index=False))
    print("\n=== Comparación costo por m3 (ago–dic, B) ===")
    print(res["costo_B"]["comparacion_global"])
    print("\n=== Presión vs interrupciones (B) ===")
    print(res["presion_B"]["resumen_presion"].round(2).to_string(index=False))
    print("\n=== Comparación de rankings (umbral cobertura >= 93%) ===")
    print(res["priorizacion"]["comparacion_rankings"].to_string(index=False))
