"""Métricas operacionales y matriz de reglas de calidad para Aguas Andinas (E2).

Implementa las seis métricas de calidad de la pauta con numeradores, denominadores,
etapa de medición y anomalías explícitos:
1. Incompletitud crítica (`calcular_incompletitud_critica`)
2. Duplicación exacta (`calcular_duplicacion_exacta`)
3. Invalidez global contando cada fila una sola vez (`calcular_invalidez`)
4. Integridad de cruces consumiendo población validada por quien integra (`calcular_integridad_cruces`)
5. Latencia excesiva > 2 h sobre pares válidos con demora >= 0, reportando negativos e inválidos (`calcular_latencia_excesiva`)
6. Cobertura analítica consumiendo población elegible y universo observ/esp del integrador (`calcular_cobertura_analitica`)

Cuando un denominador es cero, la tasa devuelve `np.nan` (ausente) y estado `'Sin datos'`.
La matriz de reglas respeta exactamente las columnas de `plantilla_reglas_calidad.csv`.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

import limpieza

UMBRAL_LATENCIA_HORAS_DOCENTE: float = 2.0
ESTADO_OK = "OK"
ESTADO_SIN_DATOS = "Sin datos"

COLUMNAS_PLANTILLA_REGLAS: tuple[str, ...] = (
    "regla_id",
    "tabla",
    "campo",
    "condicion",
    "severidad",
    "denominador",
    "filas_evaluadas",
    "filas_fallidas",
    "tratamiento",
    "justificacion",
    "impacto_KPI",
)

CAMPOS_CRITICOS_DEFAULT: tuple[str, ...] = (
    "medicion_id",
    "fecha",
    "sector_id",
    "volumen_entrada",
    "volumen_salida",
    "unidad_volumen",
    "energia_kwh",
    "minutos_interrupcion",
    "presion_bar",
)

DEFINICIONES_REGLAS_E2: dict[str, dict[str, str]] = {
    "R01": {
        "tabla": "telemetria_horaria",
        "campo": "esquema_archivo",
        "condicion": "Archivo ausente, hash SHA-256 alterado, columnas faltantes o columnas inesperadas",
        "severidad": "alta",
        "denominador": "Archivos esperados evaluados contra metadatos.json",
        "tratamiento": "Auditar reporte R01 sin modificar archivos originales; alinear esquema esperado",
        "justificacion": "Garantiza reproducibilidad e integridad de la fuente antes de transformar",
        "impacto_KPI": "Todos los KPI si faltan lotes o cambian columnas críticas",
        "clasificacion": "defecto",
    },
    "R02": {
        "tabla": "telemetria_horaria",
        "campo": "volumen_entrada, volumen_salida, presion_bar, energia_kwh, minutos_interrupcion",
        "condicion": "Cadena informada no convertible a número con punto o coma decimal sin miles",
        "severidad": "alta",
        "denominador": "Filas deduplicadas con al menos un campo numérico informado en origen",
        "tratamiento": "Normalizar coma decimal válida; conservar raw y dejar NA tipado en texto no convertible",
        "justificacion": "Contrato numérico admite punto o coma decimal sin miles; textos como PENDIENTE no son cero",
        "impacto_KPI": "Diferencia de volúmenes, intensidad/costo energético, continuidad y presión baja",
        "clasificacion": "defecto",
    },
    "R03": {
        "tabla": "telemetria_horaria",
        "campo": "fecha, cargado_en",
        "condicion": "Fecha UTC inválida/imposible, fuera de la ventana del lote, o fuera de fecha <= cargado_en <= corte_lote",
        "severidad": "alta",
        "denominador": "Filas deduplicadas con fecha o cargado_en informados en origen",
        "tratamiento": "Parsear ISO y dd/mm/YYYY UTC; anular fechas imposibles; marcar fuera de ventana o carga anómala",
        "justificacion": "Ubica cada lectura en su hora UTC y corte de lote sin usar el reloj actual",
        "impacto_KPI": "Cobertura temporal, continuidad, cruces de vigencia/tarifas y latencia",
        "clasificacion": "defecto",
    },
    "R04": {
        "tabla": "telemetria_horaria",
        "campo": "11 columnas de negocio",
        "condicion": "Copia exacta en todas las columnas originales de negocio (sin procedencia)",
        "severidad": "alta",
        "denominador": "Filas recibidas en el lote antes de deduplicar",
        "tratamiento": "Retirar copias adicionales conservando una aparición y auditando las retiradas en bitácora",
        "justificacion": "Evita doble conteo de volúmenes, energía y exposición interrumpida",
        "impacto_KPI": "Infla sumas y exposición si no se retiran antes de agregar",
        "clasificacion": "defecto",
    },
    "R05": {
        "tabla": "telemetria_horaria",
        "campo": "medicion_id, sector_id+fecha",
        "condicion": "Mismo medicion_id con valores distintos o mismo sector_id válido + fecha válida repetido",
        "severidad": "alta",
        "denominador": "Filas deduplicadas con clave principal o par sector-fecha validable",
        "tratamiento": "Enviar todas las variantes en conflicto a cuarentena; ninguna política elige la primera fila",
        "justificacion": "Sin evidencia externa no puede decidirse cuál variante conflictiva es la verdadera",
        "impacto_KPI": "Sesgo por selección arbitraria o doble conteo en todos los KPI del sector-hora",
        "clasificacion": "defecto",
    },
    "R06": {
        "tabla": "telemetria_horaria",
        "campo": "medicion_id, fecha, sector_id, volumen_entrada, volumen_salida, unidad_volumen, energia_kwh, minutos_interrupcion, presion_bar",
        "condicion": "Al menos un campo crítico vacío en origen (excluidos nulos estructurales declarados)",
        "severidad": "media",
        "denominador": "Filas deduplicadas evaluadas",
        "tratamiento": "Conservar nulo tipado separado de no parseable; nunca imputar cero",
        "justificacion": "Un dato no capturado reduce población elegible del KPI correspondiente, no equivale a actividad cero",
        "impacto_KPI": "Reduce cobertura analítica de los KPI que dependen del campo faltante",
        "clasificacion": "defecto",
    },
    "R07": {
        "tabla": "telemetria_horaria",
        "campo": "sector_id, modo_operacion",
        "condicion": "Categoría fuera de dominio del diccionario o catálogo tras normalizar espacios y mayúsculas",
        "severidad": "alta",
        "denominador": "Filas deduplicadas con sector_id o modo_operacion informados",
        "tratamiento": "Normalizar variantes inequívocas de formato y marcar valores fuera de dominio",
        "justificacion": "Evita pérdida de filas por espacios/mayúsculas y bloquea sectores inexistentes (NO_EXISTE)",
        "impacto_KPI": "Asignación por sector, segmentación por modo de operación y cobertura por sector",
        "clasificacion": "defecto",
    },
    "R08": {
        "tabla": "telemetria_horaria × dimensiones/complementarios",
        "campo": "sector_id, fecha, mes",
        "condicion": "Clave foránea sin correspondencia o con múltiples coincidencias de vigencia histórica",
        "severidad": "alta",
        "denominador": "Filas deduplicadas evaluadas en cruce por integración (José)",
        "tratamiento": "Separar cero coincidencias de múltiples coincidencias según validación de integración",
        "justificacion": "Cada hecho requiere exactamente una vigencia histórica [desde, hasta) y tarifa N:1 en ago-dic",
        "impacto_KPI": "Continuidad ponderada por conexiones, exposición interrumpida y costo energético",
        "clasificacion": "defecto",
    },
    "R09": {
        "tabla": "telemetria_horaria",
        "campo": "unidad_volumen, volumen_entrada, volumen_salida",
        "condicion": "unidad_volumen fuera de {m3, L}",
        "severidad": "alta",
        "denominador": "Filas deduplicadas con unidad_volumen informada",
        "tratamiento": "Convertir ambos volúmenes de L a m3 (/1000) conservando unidad original; no convertir unidad desconocida",
        "justificacion": "Mezclar litros con m3 multiplica por 1000 los volúmenes; unidad desconocida no es adivinable",
        "impacto_KPI": "Diferencia de volúmenes, intensidad energética y costo energético por m3",
        "clasificacion": "defecto",
    },
    "R10": {
        "tabla": "telemetria_horaria",
        "campo": "volumen_entrada, volumen_salida, presion_bar, energia_kwh, minutos_interrupcion",
        "condicion": "Magnitud negativa o minutos_interrupcion fuera de [0, 60]",
        "severidad": "alta",
        "denominador": "Filas deduplicadas con al menos una magnitud numérica válida",
        "tratamiento": "Marcar incumplimientos de rango. La comparación salida-entrada se conserva como alerta para R12",
        "justificacion": "Respeta límites físicos del contrato docente preservando evidencia del defecto",
        "impacto_KPI": "Continuidad, exposición, diferencia de volúmenes, intensidad energética y presión baja",
        "clasificacion": "defecto",
    },
    "R11": {
        "tabla": "telemetria_horaria vs. calendario_sector_hora",
        "campo": "sector_id, fecha",
        "condicion": "Fecha no alineada a hora UTC exacta, sector inválido, sector-hora duplicado o ausencia en grilla",
        "severidad": "alta",
        "denominador": "Población evaluada en calendario e integración (José)",
        "tratamiento": "Dejar horas ausentes visibles en grilla sin rellenar con cero; reportar límites 0/60",
        "justificacion": "La cobertura horaria por sector requiere contrastar hechos contra las 262.800 horas-sector esperadas",
        "impacto_KPI": "Continuidad observada, límites de continuidad y cobertura por sector",
        "clasificacion": "defecto",
    },
    "R12": {
        "tabla": "telemetria_horaria × sectores_historial",
        "campo": "conexiones, capacidad_m3_h, volumen_entrada_m3, volumen_salida_m3",
        "condicion": "Magnitud horaria supera capacidad_m3_h vigente o alerta de salida mayor que entrada",
        "severidad": "media",
        "denominador": "Filas con cruce vigente válido y volúmenes en m3 evaluadas por integración (José)",
        "tratamiento": "Marcar alerta de plausibilidad/medición sin asumir causa física ni borrar registro",
        "justificacion": "Separa anomalías de magnitud/sensores de pérdidas operacionales reales",
        "impacto_KPI": "Priorización entre inspección operacional e inspección de sensores",
        "clasificacion": "extremo_plausible",
    },
}


def _tasa_segura(numerador: int, denominador: int) -> tuple[float, str]:
    """Calcula `100 * numerador / denominador`, devolviendo `(np.nan, 'Sin datos')` si `denominador == 0`."""
    if denominador <= 0:
        return (float("nan"), ESTADO_SIN_DATOS)
    return (100.0 * float(numerador) / float(denominador), ESTADO_OK)


def calcular_incompletitud_critica(
    df: pd.DataFrame,
    campos_criticos: Sequence[str] = CAMPOS_CRITICOS_DEFAULT,
    *,
    etapa: str = "deduplicado_origen",
    usar_nulo_origen: bool = True,
    nulos_estructurales_por_campo: Mapping[str, pd.Series] | None = None,
) -> dict[str, Any]:
    """Métrica 1: `100 × celdas críticas ausentes / celdas críticas esperadas` (excluidos nulos estructurales).

    - Si `usar_nulo_origen=True` (etapa cruda/deduplicada de origen) y existen las banderas `_r06_nulo_orig_<campo>`
      o `<campo>_raw`, mide nulos reales de captura en origen (sin mezclar cadenas no parseables de R02/R03).
    - Si `usar_nulo_origen=False` (etapa preparada post-tipado), mide valores ausentes (`isna()`) en las columnas
      tipadas del DataFrame entregado.
    - `nulos_estructurales_por_campo` permite excluir celdas estructuralmente ausentes declaradas (p. ej. tarifa ene-jul).
    """
    campos = list(dict.fromkeys(campos_criticos))
    n_filas = int(len(df))
    estructurales = dict(nulos_estructurales_por_campo) if nulos_estructurales_por_campo is not None else {}

    celdas_ausentes = 0
    celdas_esperadas = 0
    celdas_estructurales_excluidas = 0
    detalle_campos: dict[str, dict[str, int]] = {}

    for col in campos:
        m_est = (
            estructurales[col].reindex(df.index).fillna(False).astype(bool)
            if col in estructurales
            else pd.Series(False, index=df.index)
        )
        evaluable = ~m_est
        n_est = int(m_est.sum())
        n_esp = int(evaluable.sum())

        flag_orig = f"_r06_nulo_orig_{col}"
        col_raw = f"{col}_raw"
        if usar_nulo_origen and flag_orig in df.columns:
            es_ausente = df[flag_orig].fillna(True).astype(bool)
        elif usar_nulo_origen and col_raw in df.columns:
            s_raw = df[col_raw].astype("string")
            es_ausente = (s_raw.isna() | s_raw.str.strip().eq("")).fillna(True).astype(bool)
        elif col in df.columns:
            es_ausente = df[col].isna()
        else:
            es_ausente = pd.Series(True, index=df.index)

        n_aus = int((es_ausente & evaluable).sum())
        celdas_ausentes += n_aus
        celdas_esperadas += n_esp
        celdas_estructurales_excluidas += n_est
        detalle_campos[col] = {
            "celdas_ausentes": n_aus,
            "celdas_esperadas": n_esp,
            "nulos_estructurales_excluidos": n_est,
        }

    valor_pct, estado = _tasa_segura(celdas_ausentes, celdas_esperadas)
    return {
        "metrica": "incompletitud_critica",
        "etapa": etapa,
        "numerador": int(celdas_ausentes),
        "denominador": int(celdas_esperadas),
        "valor_pct": valor_pct,
        "unidad": "%",
        "estado": estado,
        "filas_evaluadas": n_filas,
        "campos_criticos": list(campos),
        "celdas_estructurales_excluidas": int(celdas_estructurales_excluidas),
        "detalle_por_campo": detalle_campos,
    }


def calcular_duplicacion_exacta(
    crudo: pd.DataFrame,
    *,
    deduplicado: pd.DataFrame | None = None,
    cols_negocio: Sequence[str] = limpieza.COLS_NEGOCIO,
    etapa: str = "recepcion_cruda",
) -> dict[str, Any]:
    """Métrica 2: `100 × copias adicionales / filas recibidas`, reportando conflictos de clave aparte."""
    filas_recibidas = int(len(crudo))
    if filas_recibidas == 0:
        dedup_df = deduplicado if deduplicado is not None else crudo
        copias_adicionales = 0
    else:
        es_copia = crudo.duplicated(subset=list(cols_negocio), keep="first")
        copias_adicionales = int(es_copia.sum())
        dedup_df = deduplicado if deduplicado is not None else crudo.loc[~es_copia]

    conflictos_pk = 0
    conflictos_sector_hora = 0
    if dedup_df is not None and not dedup_df.empty:
        if "_r05_conflicto_medicion_id" in dedup_df.columns:
            conflictos_pk = int(dedup_df["_r05_conflicto_medicion_id"].fillna(False).sum())
        elif "medicion_id" in dedup_df.columns:
            m_nn = dedup_df["medicion_id"].notna()
            conflictos_pk = int(dedup_df.loc[m_nn, "medicion_id"].duplicated(keep=False).sum())

        if "_r05_conflicto_sector_hora" in dedup_df.columns:
            conflictos_sector_hora = int(dedup_df["_r05_conflicto_sector_hora"].fillna(False).sum())

    valor_pct, estado = _tasa_segura(copias_adicionales, filas_recibidas)
    return {
        "metrica": "duplicacion_exacta",
        "etapa": etapa,
        "numerador": int(copias_adicionales),
        "denominador": int(filas_recibidas),
        "valor_pct": valor_pct,
        "unidad": "%",
        "estado": estado,
        "filas_deduplicadas": int(filas_recibidas - copias_adicionales),
        "conflictos_medicion_id_aparte": int(conflictos_pk),
        "conflictos_sector_hora_aparte": int(conflictos_sector_hora),
    }


def calcular_invalidez(
    deduplicado: pd.DataFrame,
    evaluaciones_reglas: Mapping[str, tuple[pd.Series, pd.Series]],
    *,
    reglas_incluidas: Sequence[str] | None = None,
    mascara_poblacion: pd.Series | None = None,
    etapa: str = "deduplicado_evaluado",
) -> dict[str, Any]:
    """Métrica 3: `100 × filas con >= 1 regla fallida / filas deduplicadas evaluadas` (cada fila cuenta una vez)."""
    idx = deduplicado.index
    pob = (
        mascara_poblacion.reindex(idx).fillna(False).astype(bool)
        if mascara_poblacion is not None
        else pd.Series(True, index=idx, dtype=bool)
    )

    # R04 se mide sobre filas recibidas antes de deduplicar; por defecto no entra en filas deduplicadas
    reglas = (
        list(reglas_incluidas)
        if reglas_incluidas is not None
        else [r for r in evaluaciones_reglas.keys() if r != "R04"]
    )

    al_menos_una_falla = pd.Series(False, index=idx, dtype=bool)
    al_menos_una_evaluada = pd.Series(False, index=idx, dtype=bool)
    total_incumplimientos_regla = 0
    fallas_por_regla: dict[str, int] = {}

    for r in reglas:
        if r not in evaluaciones_reglas:
            raise KeyError(f"La regla '{r}' no existe en evaluaciones_reglas.")
        falla, evaluada = evaluaciones_reglas[r]
        m_evaluada = evaluada.reindex(idx).fillna(False).astype(bool) & pob
        f_r = falla.reindex(idx).fillna(False).astype(bool) & m_evaluada
        al_menos_una_evaluada |= m_evaluada
        cnt = int(f_r.sum())
        fallas_por_regla[r] = cnt
        total_incumplimientos_regla += cnt
        al_menos_una_falla |= f_r

    numerador = int(al_menos_una_falla.sum())
    denominador = int(al_menos_una_evaluada.sum())
    valor_pct, estado = _tasa_segura(numerador, denominador)
    return {
        "metrica": "invalidez",
        "etapa": etapa,
        "numerador": numerador,
        "denominador": denominador,
        "valor_pct": valor_pct,
        "unidad": "%",
        "estado": estado,
        "reglas_consideradas": reglas,
        "total_eventos_regla_fallida": int(total_incumplimientos_regla),
        "fallas_por_regla": fallas_por_regla,
    }


def calcular_integridad_cruces(
    conteo_coincidencias: pd.Series | Sequence[int] | None = None,
    *,
    mascara_claves_evaluadas: pd.Series | Sequence[bool] | None = None,
    claves_evaluadas: int | None = None,
    cero_coincidencias: int | None = None,
    multiples_coincidencias: int | None = None,
    nombre_cruce: str = "cruce_integracion",
    etapa: str = "integracion_validada",
) -> dict[str, Any]:
    """Métrica 4: `100 × claves sin correspondencia válida única / claves evaluadas`, separando 0 y >1.

    Consume la población validada por quien integra (José), ya sea como serie de número de
    coincidencias por clave evaluada (`0`, `1`, `2`, ...) o como contadores explícitos auditados.
    No inventa resultados cuando no se ha ejecutado el cruce.
    """
    if conteo_coincidencias is not None:
        s_cnt = pd.Series(conteo_coincidencias)
        if mascara_claves_evaluadas is not None:
            m_ev = pd.Series(mascara_claves_evaluadas, index=s_cnt.index).fillna(False).astype(bool)
            s_eval = s_cnt.loc[m_ev]
        else:
            s_eval = s_cnt.loc[s_cnt.notna()]
        s_num = pd.to_numeric(s_eval, errors="coerce")
        if (s_num.isna() | s_num.lt(0) | s_num.mod(1).ne(0)).any():
            raise ValueError("Cada clave evaluada debe tener un conteo entero no negativo.")
        den = int(len(s_num))
        n_cero = int(s_num.eq(0).sum())
        n_mult = int(s_num.gt(1).sum())
        n_unica = int(s_num.eq(1).sum())
    elif claves_evaluadas is not None and cero_coincidencias is not None and multiples_coincidencias is not None:
        den = int(claves_evaluadas)
        n_cero = int(cero_coincidencias)
        n_mult = int(multiples_coincidencias)
        if den < 0 or n_cero < 0 or n_mult < 0 or (n_cero + n_mult) > den:
            raise ValueError("Contadores de integridad de cruces inconsistentes.")
        n_unica = int(den - n_cero - n_mult)
    else:
        raise ValueError(
            "Debe proveer `conteo_coincidencias` o los tres contadores explícitos "
            "(`claves_evaluadas`, `cero_coincidencias`, `multiples_coincidencias`)."
        )

    numerador = int(n_cero + n_mult)
    valor_pct, estado = _tasa_segura(numerador, den)
    return {
        "metrica": "integridad_cruces",
        "nombre_cruce": nombre_cruce,
        "etapa": etapa,
        "numerador": numerador,
        "denominador": den,
        "valor_pct": valor_pct,
        "unidad": "%",
        "estado": estado,
        "cero_coincidencias": n_cero,
        "multiples_coincidencias": n_mult,
        "coincidencia_unica_valida": n_unica,
    }


def calcular_latencia_excesiva(
    df: pd.DataFrame,
    *,
    umbral_horas: float = UMBRAL_LATENCIA_HORAS_DOCENTE,
    col_fecha: str = "fecha",
    col_cargado_en: str = "cargado_en",
    col_corte_lote: str | None = "corte_lote_utc",
    etapa: str = "deduplicado",
) -> dict[str, Any]:
    """Métrica 5: porcentaje con demora superior al umbral sobre pares válidos al corte.

    Reporta por separado los pares con fechas inválidas/ausentes, las cargas anteriores al evento
    (demora negativa), las cargas posteriores al corte del lote y la cobertura sobre filas totales.
    Las demoras negativas y las cargas posteriores al corte quedan fuera del denominador.
    """
    n_total = int(len(df))
    if n_total == 0:
        valor_pct, estado = _tasa_segura(0, 0)
        return {
            "metrica": "latencia_excesiva",
            "etapa": etapa,
            "umbral_horas": float(umbral_horas),
            "numerador": 0,
            "denominador": 0,
            "valor_pct": valor_pct,
            "unidad": "%",
            "estado": estado,
            "filas_totales": 0,
            "pares_fechas_validos": 0,
            "pares_fechas_invalidos_o_ausentes": 0,
            "demora_negativa_carga_antes_evento": 0,
            "carga_posterior_corte_lote": 0,
            "cobertura_denominador_pct": float("nan"),
        }

    f_negocio = df[col_fecha]
    f_carga = df[col_cargado_en]
    pares_validos = f_negocio.notna() & f_carga.notna()
    demora_h = (f_carga - f_negocio).dt.total_seconds() / 3600.0

    negativos = pares_validos & (demora_h < 0)
    post_corte = pd.Series(False, index=df.index)
    if col_corte_lote is not None and col_corte_lote in df.columns:
        corte_s = df[col_corte_lote]
        post_corte = f_carga.notna() & corte_s.notna() & (f_carga > corte_s)
    elif "_r03_carga_despues_corte" in df.columns:
        post_corte = df["_r03_carga_despues_corte"].fillna(False)

    evaluables = pares_validos & ~negativos & ~post_corte
    excesivos = evaluables & (demora_h > float(umbral_horas))

    num = int(excesivos.sum())
    den = int(evaluables.sum())
    n_pares_validos = int(pares_validos.sum())
    n_pares_invalidos = int(n_total - n_pares_validos)
    n_negativos = int(negativos.sum())

    valor_pct, estado = _tasa_segura(num, den)
    cob_pct, _ = _tasa_segura(den, n_total)
    return {
        "metrica": "latencia_excesiva",
        "etapa": etapa,
        "umbral_horas": float(umbral_horas),
        "numerador": num,
        "denominador": den,
        "valor_pct": valor_pct,
        "unidad": "%",
        "estado": estado,
        "filas_totales": n_total,
        "pares_fechas_validos": n_pares_validos,
        "pares_fechas_invalidos_o_ausentes": n_pares_invalidos,
        "demora_negativa_carga_antes_evento": n_negativos,
        "carga_posterior_corte_lote": int(post_corte.sum()),
        "cobertura_denominador_pct": cob_pct,
    }


def calcular_cobertura_analitica(
    elegibles: pd.Series | Sequence[bool] | int,
    universo: pd.Series | Sequence[bool] | int,
    *,
    tipo_universo: str,
    kpi: str = "general",
    politica: str = "sin_especificar",
    etapa: str = "integracion_kpi",
) -> dict[str, Any]:
    """Métrica 6: `100 × unidades válidas elegibles para el KPI / universo observado o esperado`.

    Exige declarar explícitamente `tipo_universo` en `{'observado', 'esperado'}` y consume
    la población validada por quien integra (máscaras booleanas alineadas o conteos enteros).
    """
    if tipo_universo not in {"observado", "esperado"}:
        raise ValueError("`tipo_universo` debe declararse explícitamente como 'observado' o 'esperado'.")

    if isinstance(elegibles, (int, np.integer)) and isinstance(universo, (int, np.integer)):
        num = int(elegibles)
        den = int(universo)
        if num < 0 or den < 0 or (den > 0 and num > den) or (den == 0 and num > 0):
            raise ValueError("Contadores de cobertura analítica inconsistentes (numerador > denominador o negativos).")
    elif not isinstance(elegibles, (int, np.integer)) and isinstance(universo, (int, np.integer)):
        s_el = pd.Series(elegibles).fillna(False).astype(bool)
        num = int(s_el.sum())
        den = int(universo)
        if den < 0 or (den > 0 and num > den) or (den == 0 and num > 0):
            raise ValueError("Numerador de elegibles supera el universo entero declarado.")
    elif not isinstance(elegibles, (int, np.integer)) and not isinstance(universo, (int, np.integer)):
        s_univ = pd.Series(universo).fillna(False).astype(bool)
        s_el = pd.Series(elegibles, index=s_univ.index).fillna(False).astype(bool)
        num = int((s_el & s_univ).sum())
        den = int(s_univ.sum())
    else:
        raise ValueError("Combinación de tipos inválida para `elegibles` y `universo`.")

    valor_pct, estado = _tasa_segura(num, den)
    return {
        "metrica": "cobertura_analitica",
        "kpi": kpi,
        "politica": politica,
        "tipo_universo": tipo_universo,
        "etapa": etapa,
        "numerador": num,
        "denominador": den,
        "valor_pct": valor_pct,
        "unidad": "%",
        "estado": estado,
    }


def resumen_metricas_calidad_preparacion(
    resultado: limpieza.ResultadoLimpieza,
    *,
    cruces_validados: Mapping[str, Mapping[str, Any]] | None = None,
    coberturas_validadas: Sequence[Mapping[str, Any]] | None = None,
    umbral_latencia_horas: float = UMBRAL_LATENCIA_HORAS_DOCENTE,
) -> pd.DataFrame:
    """Consolida en tabla las métricas de calidad disponibles sin inventar cruces ni coberturas externas."""
    filas: list[dict[str, Any]] = []

    m_inc = calcular_incompletitud_critica(
        resultado.deduplicado,
        campos_criticos=tuple(resultado.metadatos.get("critical", CAMPOS_CRITICOS_DEFAULT)),
        etapa="deduplicado_origen",
        usar_nulo_origen=True,
    )
    filas.append({
        "metrica": m_inc["metrica"],
        "subambito": "campos_criticos_telemetria",
        "etapa": m_inc["etapa"],
        "numerador": m_inc["numerador"],
        "denominador": m_inc["denominador"],
        "valor_pct": m_inc["valor_pct"],
        "unidad": m_inc["unidad"],
        "estado": m_inc["estado"],
    })

    m_dup = calcular_duplicacion_exacta(
        resultado.crudo,
        deduplicado=resultado.deduplicado,
        etapa="recepcion_cruda",
    )
    filas.append({
        "metrica": m_dup["metrica"],
        "subambito": "telemetria_3_lotes",
        "etapa": m_dup["etapa"],
        "numerador": m_dup["numerador"],
        "denominador": m_dup["denominador"],
        "valor_pct": m_dup["valor_pct"],
        "unidad": m_dup["unidad"],
        "estado": m_dup["estado"],
    })

    m_inv = calcular_invalidez(
        resultado.deduplicado,
        resultado.evaluaciones_reglas,
        etapa="deduplicado_evaluado",
    )
    filas.append({
        "metrica": m_inv["metrica"],
        "subambito": ";".join(m_inv["reglas_consideradas"]),
        "etapa": m_inv["etapa"],
        "numerador": m_inv["numerador"],
        "denominador": m_inv["denominador"],
        "valor_pct": m_inv["valor_pct"],
        "unidad": m_inv["unidad"],
        "estado": m_inv["estado"],
    })

    m_lat = calcular_latencia_excesiva(
        resultado.deduplicado,
        umbral_horas=umbral_latencia_horas,
        etapa="deduplicado",
    )
    filas.append({
        "metrica": m_lat["metrica"],
        "subambito": f"umbral_{umbral_latencia_horas:g}h",
        "etapa": m_lat["etapa"],
        "numerador": m_lat["numerador"],
        "denominador": m_lat["denominador"],
        "valor_pct": m_lat["valor_pct"],
        "unidad": m_lat["unidad"],
        "estado": m_lat["estado"],
    })

    if cruces_validados:
        for nombre_cruce, params in cruces_validados.items():
            m_cr = calcular_integridad_cruces(nombre_cruce=nombre_cruce, **params)
            filas.append({
                "metrica": m_cr["metrica"],
                "subambito": nombre_cruce,
                "etapa": m_cr["etapa"],
                "numerador": m_cr["numerador"],
                "denominador": m_cr["denominador"],
                "valor_pct": m_cr["valor_pct"],
                "unidad": m_cr["unidad"],
                "estado": m_cr["estado"],
            })

    if coberturas_validadas:
        for params in coberturas_validadas:
            m_cob = calcular_cobertura_analitica(**params)
            filas.append({
                "metrica": m_cob["metrica"],
                "subambito": f"{m_cob['kpi']}|{m_cob['politica']}|{m_cob['tipo_universo']}",
                "etapa": m_cob["etapa"],
                "numerador": m_cob["numerador"],
                "denominador": m_cob["denominador"],
                "valor_pct": m_cob["valor_pct"],
                "unidad": m_cob["unidad"],
                "estado": m_cob["estado"],
            })

    return pd.DataFrame(filas)


def construir_matriz_reglas(
    resultado: limpieza.ResultadoLimpieza,
    *,
    incluir_columnas_lote_clasificacion: bool = False,
    incluir_total: bool = True,
    lotes: Sequence[str] = limpieza.LOTES,
) -> pd.DataFrame:
    """Genera la matriz de reglas respetando las columnas de `plantilla_reglas_calidad.csv`.

    - Solo incluye reglas realmente evaluadas: R01–R07, R09, R10 y aquellas externas (R08/R11/R12)
      que hayan sido integradas explícitamente en `resultado.evaluaciones_reglas` (no inventa conteos).
    - Si `incluir_columnas_lote_clasificacion=False` (por defecto), devuelve exactamente las 11 columnas
      de `plantilla_reglas_calidad.csv`. Si es `True`, añade `lote` y `clasificacion` al final como en E1.
    """
    crudo = resultado.crudo
    dedup = resultado.deduplicado
    copias = resultado.copias_retiradas
    rep_r01 = resultado.reporte_r01
    ev = resultado.evaluaciones_reglas

    ambitos: list[str] = [l for l in lotes if (
        (not crudo.empty and (crudo["lote"] == l).any())
        or (not rep_r01.empty and (rep_r01["lote"] == l).any())
    )]
    if not ambitos and not dedup.empty:
        ambitos = sorted(dedup["lote"].dropna().unique().tolist())
    if incluir_total and len(ambitos) > 1 and not incluir_columnas_lote_clasificacion:
        # En formato estricto de plantilla (sin columna lote), consolidar total global
        ambitos_iter = ["total"]
    elif incluir_total and incluir_columnas_lote_clasificacion:
        ambitos_iter = ambitos + ["total"]
    elif not incluir_columnas_lote_clasificacion:
        ambitos_iter = ["total"]
    else:
        ambitos_iter = ambitos

    orden_reglas = ["R01", "R02", "R03", "R04", "R05", "R06", "R07", "R08", "R09", "R10", "R11", "R12"]
    reglas_presentes = [r for r in orden_reglas if (r == "R04" or r == "R01" or r in ev)]
    for r_extra in ev.keys():
        if r_extra not in reglas_presentes:
            reglas_presentes.append(r_extra)

    filas: list[dict[str, Any]] = []
    for r_id in reglas_presentes:
        meta_r = DEFINICIONES_REGLAS_E2.get(r_id, {
            "tabla": "telemetria_horaria",
            "campo": "externo",
            "condicion": f"Control integrado {r_id}",
            "severidad": "alta",
            "denominador": "Filas deduplicadas evaluadas",
            "tratamiento": "Según acuerdo de integración",
            "justificacion": "Regla integrada externamente",
            "impacto_KPI": "Según dependencia del KPI",
            "clasificacion": "defecto",
        })

        for amb in ambitos_iter:
            if r_id == "R01":
                sub_r01 = rep_r01 if amb == "total" else rep_r01.loc[rep_r01["lote"] == amb]
                evaluadas = int(len(sub_r01))
                fallidas = int((~sub_r01["cumple_r01"]).sum()) if not sub_r01.empty else 0
            elif r_id == "R04":
                en_c = pd.Series(True, index=crudo.index) if amb == "total" else crudo["lote"].eq(amb)
                en_ret = pd.Series(True, index=copias.index) if amb == "total" else copias["lote"].eq(amb)
                evaluadas = int(en_c.sum())
                fallidas = int(en_ret.sum())
            else:
                f_s, e_s = ev[r_id]
                en_d = pd.Series(True, index=dedup.index) if amb == "total" else dedup["lote"].eq(amb)
                evaluadas = int((e_s & en_d).sum())
                fallidas = int((f_s & en_d).sum())

            reg_dict: dict[str, Any] = {
                "regla_id": r_id,
                "tabla": meta_r["tabla"],
                "campo": meta_r["campo"],
                "condicion": meta_r["condicion"],
                "severidad": meta_r["severidad"],
                "denominador": meta_r["denominador"],
                "filas_evaluadas": evaluadas,
                "filas_fallidas": fallidas,
                "tratamiento": meta_r["tratamiento"],
                "justificacion": meta_r["justificacion"],
                "impacto_KPI": meta_r["impacto_KPI"],
            }
            if incluir_columnas_lote_clasificacion:
                reg_dict["lote"] = amb
                reg_dict["clasificacion"] = meta_r["clasificacion"]
            filas.append(reg_dict)

    cols_out = list(COLUMNAS_PLANTILLA_REGLAS)
    if incluir_columnas_lote_clasificacion:
        cols_out += ["lote", "clasificacion"]
    return pd.DataFrame(filas).reindex(columns=cols_out)


def exportar_evidencia_calidad(
    resultado: limpieza.ResultadoLimpieza,
    directorio_salida: str | Path,
    *,
    cruces_validados: Mapping[str, Mapping[str, Any]] | None = None,
    coberturas_validadas: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Path]:
    """Escribe matriz de reglas (plantilla y desglose por lote) y métricas sobrescribiendo sin anexar."""
    out_dir = Path(directorio_salida)
    out_dir.mkdir(parents=True, exist_ok=True)

    matriz_plantilla = construir_matriz_reglas(resultado, incluir_columnas_lote_clasificacion=False)
    matriz_por_lote = construir_matriz_reglas(resultado, incluir_columnas_lote_clasificacion=True)
    resumen_m = resumen_metricas_calidad_preparacion(
        resultado,
        cruces_validados=cruces_validados,
        coberturas_validadas=coberturas_validadas,
    )
    detalle_latencia = calcular_latencia_excesiva(resultado.deduplicado)

    rutas = {
        "matriz_reglas": out_dir / "matriz_reglas.csv",
        "matriz_reglas_por_lote": out_dir / "matriz_reglas_por_lote.csv",
        "metricas_calidad": out_dir / "metricas_calidad.csv",
        "detalle_latencia": out_dir / "detalle_latencia.json",
    }
    matriz_plantilla.to_csv(rutas["matriz_reglas"], index=False, mode="w", encoding="utf-8")
    matriz_por_lote.to_csv(rutas["matriz_reglas_por_lote"], index=False, mode="w", encoding="utf-8")
    resumen_m.to_csv(rutas["metricas_calidad"], index=False, mode="w", encoding="utf-8")
    rutas["detalle_latencia"].write_text(
        json.dumps(detalle_latencia, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return rutas


def _cli() -> int:
    parser = argparse.ArgumentParser(
        description="Calcula métricas de calidad y matriz de reglas para Aguas Andinas (E2)."
    )
    parser.add_argument(
        "--raiz-datos",
        type=Path,
        default=limpieza.RAIZ_DATOS_DEFAULT,
        help="Ruta a 04_Aguas_Andinas_alumnos (contiene metadatos.json y datos/).",
    )
    parser.add_argument(
        "--salida",
        type=Path,
        default=None,
        help="Directorio opcional para exportar evidencia de calidad (ej. /private/tmp/e2_out).",
    )
    parser.add_argument(
        "--incluir-deduplicado",
        action="store_true",
        help="Exporta también la telemetría deduplicada al directorio indicado en --salida.",
    )
    args = parser.parse_args()
    if args.incluir_deduplicado and args.salida is None:
        parser.error("--incluir-deduplicado requiere --salida")

    res = limpieza.ejecutar_limpieza(args.raiz_datos, estricto_hashes=True)
    metricas_df = resumen_metricas_calidad_preparacion(res)
    lat = calcular_latencia_excesiva(res.deduplicado)
    print(metricas_df.to_string(index=False))
    print(json.dumps(lat, indent=2, ensure_ascii=False))
    if args.salida is not None:
        limpieza.exportar_evidencia_limpieza(
            res, args.salida, incluir_deduplicado=args.incluir_deduplicado,
        )
        exportar_evidencia_calidad(res, args.salida)
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
