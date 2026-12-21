"""Vistas y figuras del tablero E2 (V1). Funciones puras, fechas en UTC.

El cálculo de KPI vive solo en indicadores.calcular_kpi. Aquí se filtra, se
ordena y se dibuja, de modo que el tablero, el notebook y los análisis de
Sepu usan exactamente los mismos números.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from indicadores import calcular_kpi

BASE = Path(__file__).resolve().parent

PALETA = {"neutro": "#9AA0A6", "acento": "#1F6FB2", "alerta": "#C8553D", "ausente": "#E6E6E6",
          "base": "#4C78A8", "actualizacion": "#72B7B2", "ampliacion": "#F58518"}
NOTA_FUENTE = "Datos simulados docentes · Caso Aguas Andinas v2 · Fechas UTC"
CORTES = {"base": "2025-07-08", "actualizacion": "2025-08-08", "ampliacion": "2026-01-08"}
META_CONTINUIDAD = 99.5
UMBRAL_COBERTURA = 80
# confiabilidad relativa al conjunto evaluado, para que funcione igual con A y con B
UMBRAL_INVALIDEZ = None
FACTOR_INVALIDEZ = 2.0
MARGEN_COBERTURA_PP = 5.0
UMBRAL_ALERTA_DEFECTO = 5.0
UMBRAL_ALERTA_COBERTURA = 90.0

NOMBRE_KPI = {"continuidad": "Continuidad", "diferencia": "Diferencia de volúmenes",
              "intensidad": "Intensidad energética", "costo": "Costo de energía",
              "presion_baja": "Presión baja", "exposicion": "Exposición"}
CAMPOS_CRITICOS = ("medicion_id", "fecha", "sector_id", "volumen_entrada", "volumen_salida",
                   "unidad_volumen", "energia_kwh", "minutos_interrupcion", "presion_bar")
COLUMNAS_KPI = ["sector_id", "periodo", "esperadas", "validas", "ausentes", "numerador", "denominador",
                "tiempo_esperado", "pesos_faltantes", "inicio", "ultima_hora", "invalidas", "valor",
                "cobertura_pct", "cobertura_ponderada_pct", "inferior_pct", "superior_pct", "meta",
                "brecha_pp", "estado", "kpi", "id", "unidad", "politica", "frecuencia"]
COLUMNAS_RANKING = ["posicion", "sector_id", "nombre_sector", "continuidad", "brecha_pp", "diferencia",
                    "intensidad", "cobertura_pct", "invalidez_pct", "p_continuidad", "p_diferencia",
                    "p_intensidad", "puntaje", "elegible_umbral", "tipo_inspeccion", "criterio"]
COLUMNAS_MAPA = ["sector_id", "periodo", "variable", "unidad", "valor", "horas_esperadas", "horas_validas",
                 "horas_ausentes", "horas_invalidas", "estado_celda", "simbolo", "politica", "grano"]
NOMBRE_VARIABLE = {"minutos_interrupcion": "Minutos de interrupción promedio por hora válida",
                   "presion_bar": "Presión promedio por hora válida", "cobertura": "Cobertura de horas válidas"}
COLUMNAS_CALIDAD = ["metrica", "numerador", "denominador", "valor_pct", "alcance", "nota", "estado"]
METRICAS = ["incompletitud_critica", "duplicacion_exacta", "invalidez", "latencia_excesiva",
            "integridad_cruces", "cobertura_analitica"]
VARIABLES_MAPA = {"minutos_interrupcion": ("continuidad", "min/h válida"),
                  "presion_bar": ("presion_baja", "bar"), "cobertura": ("continuidad", "% de horas válidas")}


# ---------------------------------------------------------------- carga y utilidades

def cargar_calendario(ruta=None):
    """entrada: ruta opcional al parquet del calendario
    desc: lee la grilla sector-hora de 2025 preparada por integración
    salida: DataFrame con 262.800 filas"""
    return pd.read_parquet(ruta or BASE / "salidas" / "datos" / "calendario_sector_hora.parquet")


def cargar_telemetria(ruta=None, columnas=None):
    """entrada: ruta opcional al parquet y lista opcional de columnas
    desc: lee la telemetría deduplicada y preparada
    salida: DataFrame con las columnas pedidas"""
    return pd.read_parquet(ruta or BASE / "salidas" / "datos" / "telemetria_preparada.parquet", columns=columnas)


def fmt_es(x, dec=1):
    """entrada: número y cantidad de decimales
    desc: formatea con punto de miles y coma decimal solo al mostrar
    salida: texto, o Sin datos si el valor falta"""
    if x is None or pd.isna(x):
        return "Sin datos"
    return f"{x:,.{dec}f}".replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _ts(x):
    """entrada: fecha en texto o Timestamp
    desc: convierte a Timestamp UTC
    salida: Timestamp con zona UTC"""
    return pd.to_datetime(x, utc=True)


def filtrar(calendario, sectores=None, desde=None, hasta=None):
    """entrada: calendario, lista de sectores y límites [desde, hasta) UTC
    desc: recorta la grilla, None significa sin filtro y lista vacía significa nada
    salida: DataFrame filtrado"""
    c = calendario
    if sectores is not None:
        c = c.loc[c.sector_id.isin(list(sectores))]
    if desde is not None:
        c = c.loc[c.fecha.ge(_ts(desde))]
    if hasta is not None:
        c = c.loc[c.fecha.lt(_ts(hasta))]
    return c


def texto_cortes(calendario, sectores=None, desde=None, hasta=None):
    """entrada: calendario y filtros de sector y período
    desc: lista los lotes que aportan horas y su fecha de corte
    salida: texto para el subtítulo o la leyenda"""
    lotes = set(filtrar(calendario, sectores, desde, hasta).lote)
    partes = [f"{k} (corte {v} UTC)" for k, v in CORTES.items() if k in lotes]
    return ", ".join(partes) if partes else "sin lotes en el filtro"


def tabla_visible(df, columnas=None):
    """entrada: DataFrame de una vista y columnas a mostrar
    desc: devuelve exactamente la tabla que se dibuja y se exporta, sin redondear
    salida: DataFrame con índice limpio"""
    if columnas is not None:
        df = df[[c for c in columnas if c in df.columns]]
    return df.reset_index(drop=True)


def a_csv(df):
    """entrada: DataFrame de una vista
    desc: serializa a CSV UTF-8 con los mismos valores de la tabla
    salida: bytes del CSV"""
    return df.to_csv(index=False, lineterminator="\n").encode("utf-8")


def _estado(df, vacio=False):
    """entrada: DataFrame y bandera de vacío
    desc: marca en attrs si la vista tiene datos
    salida: el mismo DataFrame con attrs estado"""
    sin = vacio or df.empty
    df.attrs["estado"] = "Sin datos" if sin else "OK"
    return df


# ---------------------------------------------------------------- vistas de datos

def kpi_vista(calendario, politica="B", periodo="total", sectores=None, desde=None, hasta=None,
              por_sector=True):
    """entrada: calendario, política, frecuencia, sectores, límites y bandera por sector
    desc: filtra y llama a indicadores.calcular_kpi sin cálculo adicional
    salida: DataFrame largo con columnas estables, vacío si no hay datos"""
    c = filtrar(calendario, sectores, desde, hasta)
    if c.empty:
        return _estado(pd.DataFrame(columns=COLUMNAS_KPI), True)
    r = calcular_kpi(c, politica, periodo=periodo, por_sector=por_sector).reindex(columns=COLUMNAS_KPI)
    return _estado(r, r.valor.isna().all())


def _rank_vacio():
    """entrada: ninguna
    desc: crea el ranking vacío con columnas estables
    salida: DataFrame vacío con estado Sin datos"""
    return _estado(pd.DataFrame(columns=COLUMNAS_RANKING), True)


def ranking(calendario, politica="B", criterio="percentiles", umbral_cobertura=UMBRAL_COBERTURA,
            desde=None, hasta=None, sectores=None, umbral_invalidez=UMBRAL_INVALIDEZ):
    """entrada: calendario, política, criterio (percentiles o brecha), umbral de cobertura y filtros
    desc: percentiles promedia percentil de peor continuidad, diferencia e intensidad (D-02), brecha ordena por brecha_pp, y el tipo es sensor/medición si la cobertura cae bajo el umbral o 5 pp bajo la mediana, o la invalidez supera 2 veces la mediana
    salida: una fila por sector con puntaje, posición y tipo de inspección, vacío si no hay datos"""
    k = kpi_vista(calendario, politica, "total", sectores, desde, hasta, True)
    if k.empty:
        return _rank_vacio()
    c = filtrar(calendario, sectores, desde, hasta)
    valor = k.pivot(index="sector_id", columns="kpi", values="valor")
    cont = k[k.kpi.eq("continuidad")].set_index("sector_id")
    r = pd.DataFrame({"continuidad": valor.get("continuidad"), "diferencia": valor.get("diferencia"),
                      "intensidad": valor.get("intensidad"), "cobertura_pct": cont.cobertura_pct})
    observadas = (cont.esperadas - cont.ausentes).where(lambda x: x.gt(0))
    r["invalidez_pct"] = 100 * cont.invalidas / observadas
    meta = c.groupby("sector_id").meta.mean().astype(float).fillna(META_CONTINUIDAD)
    r["brecha_pp"] = r.continuidad - meta.reindex(r.index).fillna(META_CONTINUIDAD)
    nombres = c.groupby("sector_id").nombre_sector.first() if "nombre_sector" in c else None
    r["nombre_sector"] = nombres.reindex(r.index) if nombres is not None else pd.NA
    r["elegible_umbral"] = True if umbral_cobertura is None else r.cobertura_pct.ge(umbral_cobertura)
    elegible = r.elegible_umbral.astype(bool)
    peor = pd.DataFrame({"p_continuidad": 100 - r.continuidad, "p_diferencia": r.diferencia,
                         "p_intensidad": r.intensidad})
    for col in peor:
        r[col] = 100 * peor.loc[elegible, col].rank(pct=True)
    pcols = ["p_continuidad", "p_diferencia", "p_intensidad"]
    if criterio == "brecha":
        r["puntaje"] = (-r.brecha_pp).where(elegible)
        claves, asc = ["brecha_pp", "diferencia", "sector_id"], [True, False, True]
    else:
        r["puntaje"] = r[pcols].mean(axis=1, skipna=True).where(elegible)
        claves, asc = ["puntaje", "diferencia", "sector_id"], [False, False, True]
    r = r.rename_axis("sector_id").reset_index()
    r["posicion"] = np.nan
    ordenado = r.loc[r.puntaje.notna()].sort_values(claves, ascending=asc, na_position="last")
    r.loc[ordenado.index, "posicion"] = np.arange(1, len(ordenado) + 1)
    # un umbral fijo no discrimina (con A todos superan 1 %, con B ninguno), por eso por defecto es relativo
    if umbral_invalidez is None:
        umbral_invalidez = FACTOR_INVALIDEZ * r.invalidez_pct.median()
    piso_cobertura = r.cobertura_pct.median() - MARGEN_COBERTURA_PP
    dudoso = (~r.elegible_umbral.astype(bool) | r.invalidez_pct.gt(umbral_invalidez)
              | r.cobertura_pct.lt(piso_cobertura))
    r["tipo_inspeccion"] = np.where(r.continuidad.isna(), "sin datos",
                                    np.where(dudoso, "sensor/medición", "operación"))
    r["criterio"] = criterio
    r = r.sort_values(["posicion", "sector_id"], na_position="last").reset_index(drop=True)
    r["posicion"] = r.posicion.astype("Int64")
    return _estado(r.reindex(columns=COLUMNAS_RANKING), r.puntaje.isna().all())


def datos_mapa_calor(calendario, politica="B", variable="minutos_interrupcion", sectores=None,
                     desde=None, hasta=None, grano="dia"):
    """entrada: calendario, política, variable, filtros y grano (hora, dia o semana)
    desc: agrega solo horas válidas por sector y período, y distingue celda ausente de inválida
    salida: DataFrame largo con una fila por celda sector-período, vacío si no hay datos"""
    c = filtrar(calendario, sectores, desde, hasta)
    if c.empty or variable not in VARIABLES_MAPA:
        return _estado(pd.DataFrame(columns=COLUMNAS_MAPA), True)
    base_kpi, unidad = VARIABLES_MAPA[variable]
    valida = c[f"elegible_{politica}_{base_kpi}"].fillna(False).astype(bool)
    dia = c.fecha.dt.normalize()
    if grano == "semana":
        dia = dia - pd.to_timedelta(c.fecha.dt.weekday, unit="D")
    formato = "%Y-%m-%d"
    if grano == "hora":
        # con grano horario cada celda es una sector-hora y las ausentes se ven una a una
        dia, formato = c.fecha, "%Y-%m-%d %H:00"
    g = pd.DataFrame({"sector_id": c.sector_id.astype(str), "periodo": dia.dt.strftime(formato),
                      "horas_esperadas": 1, "horas_validas": valida.astype(int),
                      "horas_ausentes": c.lecturas.eq(0).astype(int)})
    medida = c[variable].astype(float).where(valida) if variable != "cobertura" else None
    s = g.groupby(["sector_id", "periodo"]).sum()
    s["horas_invalidas"] = s.horas_esperadas - s.horas_validas - s.horas_ausentes
    if variable == "cobertura":
        s["valor"] = 100 * s.horas_validas / s.horas_esperadas
    else:
        s["valor"] = medida.groupby([g.sector_id, g.periodo]).mean()
    con_dato = s.horas_validas.gt(0) | (variable == "cobertura")
    s["estado_celda"] = np.select([con_dato, s.horas_invalidas.eq(0)], ["con dato", "ausente"], "inválida")
    s["simbolo"] = s.estado_celda.map({"con dato": "", "ausente": "∅", "inválida": "×"})
    s = s.reset_index().assign(variable=variable, unidad=unidad, politica=politica, grano=grano)
    return _estado(s.reindex(columns=COLUMNAS_MAPA), False)


@lru_cache(maxsize=1)
def _globales():
    """entrada: ninguna
    desc: lee las métricas globales de integración
    salida: DataFrame de metricas_integradas.csv"""
    return pd.read_csv(BASE / "salidas" / "tablas" / "metricas_integradas.csv")


@lru_cache(maxsize=1)
def _copias():
    """entrada: ninguna
    desc: lee las 764 copias exactas retiradas con su sector y fecha
    salida: DataFrame con fecha convertida a UTC"""
    d = pd.read_csv(BASE / "salidas" / "tablas" / "copias_retiradas_r04.csv", usecols=["sector_id", "fecha"])
    d["fecha"] = pd.to_datetime(d.fecha, utc=True, errors="coerce")
    return d


def _fila_calidad(metrica, num, den, alcance, nota):
    """entrada: nombre, numerador, denominador, alcance y nota
    desc: arma una fila con tasa porcentual, NaN si el denominador es cero
    salida: diccionario con las columnas de calidad"""
    ok = den is not None and den > 0
    return {"metrica": metrica, "numerador": num if ok else 0, "denominador": den if ok else 0,
            "valor_pct": 100 * num / den if ok else np.nan, "alcance": alcance,
            "nota": nota if ok else "Sin datos", "estado": "OK" if ok else "Sin datos"}


def _mascara_telemetria(telemetria, calendario, sectores, desde, hasta):
    """entrada: telemetría, calendario y filtros
    desc: selecciona filas por sector y hora enlazados, o todas si el filtro cubre el año completo
    salida: máscara booleana y bandera de filtro total"""
    lo, hi = calendario.fecha.min(), calendario.fecha.max() + pd.Timedelta("1h")
    todos = set(calendario.sector_id.unique())
    total = ((sectores is None or todos <= set(sectores)) and (desde is None or _ts(desde) <= lo)
             and (hasta is None or _ts(hasta) >= hi))
    if total:
        return pd.Series(True, index=telemetria.index), True
    m = pd.Series(False, index=telemetria.index)
    if sectores is not None and len(sectores) == 0:
        return m, False
    m = telemetria.fecha_hora_utc_enlace.notna()
    if sectores is not None:
        m &= telemetria.sector_id_enlace.isin(list(sectores))
    if desde is not None:
        m &= telemetria.fecha_hora_utc_enlace.ge(_ts(desde))
    if hasta is not None:
        m &= telemetria.fecha_hora_utc_enlace.lt(_ts(hasta))
    return m.fillna(False).astype(bool), False


def metricas_calidad(calendario, telemetria, politica="B", sectores=None, desde=None, hasta=None):
    """entrada: calendario, telemetría preparada, política y filtros de sector y período
    desc: calcula las 6 métricas con numerador y denominador, filtradas cuando los datos lo permiten
    salida: DataFrame de 6 filas con alcance filtrado o global y nota"""
    g = _globales().set_index(["metrica", "subambito"])
    kpi_c = kpi_vista(calendario, politica, "total", sectores, desde, hasta, False)
    kpi_c = kpi_c[kpi_c.kpi.eq("continuidad")]
    cob = _fila_calidad("cobertura_analitica", int(kpi_c.validas.sum()), int(kpi_c.esperadas.sum()), "filtrado",
                        f"Horas válidas de continuidad sobre horas esperadas, política {politica}")
    cruces = g.loc["integridad_cruces"]
    hist = cruces.loc["historial"]
    glob_cruces = _fila_calidad(
        "integridad_cruces", int(hist.numerador), int(hist.denominador), "global",
        "Global, no se filtra. Historial " + fmt_es(hist.valor_pct, 2) + " %, tarifa "
        + fmt_es(cruces.loc["tarifa", "valor_pct"], 2) + " % y meta " + fmt_es(cruces.loc["meta", "valor_pct"], 2) + " %")
    if telemetria is None:
        filas = []
        for m in ("incompletitud_critica", "duplicacion_exacta", "invalidez", "latencia_excesiva"):
            f = g.loc[m].iloc[0]
            filas.append(_fila_calidad(m, int(f.numerador), int(f.denominador), "global", "Global, sin telemetría cargada"))
        return _estado(pd.DataFrame([*filas, glob_cruces, cob], columns=COLUMNAS_CALIDAD).reindex(columns=COLUMNAS_CALIDAD), False)
    m, total = _mascara_telemetria(telemetria, calendario, sectores, desde, hasta)
    t = telemetria.loc[m]
    nota_f = "Filas sin sector u hora enlazable quedan fuera del filtro" if not total else "Filtro completo, coincide con el global"
    flags = [f"_r06_nulo_orig_{c}" for c in CAMPOS_CRITICOS]
    inc = _fila_calidad("incompletitud_critica", int(t[flags].sum().sum()), len(t) * len(flags), "filtrado",
                        "Celdas críticas nulas en origen sobre celdas esperadas. " + nota_f)
    copias = _copias()
    if total:
        n_copias = len(copias)
    else:
        mc = pd.Series(True, index=copias.index) if sectores is None else copias.sector_id.isin(list(sectores))
        if desde is not None:
            mc &= copias.fecha.ge(_ts(desde))
        if hasta is not None:
            mc &= copias.fecha.lt(_ts(hasta))
        n_copias = int(mc.sum())
    dup = _fila_calidad("duplicacion_exacta", n_copias, len(t) + n_copias, "filtrado",
                        "Copias exactas retiradas sobre filas recibidas. " + nota_f)
    inv = _fila_calidad("invalidez", int(t.reglas_fallidas.fillna("").ne("").sum()), len(t), "filtrado",
                        "Filas con al menos una regla fallida sobre filas deduplicadas. " + nota_f)
    ev = t.latencia_horas.notna() & ~t._r03_carga_antes_evento.fillna(False) & ~t._r03_carga_despues_corte.fillna(False)
    lat = _fila_calidad("latencia_excesiva", int((ev & t.latencia_horas.gt(2)).sum()), int(ev.sum()), "filtrado",
                        "Carga con más de 2 h de atraso sobre pares de fechas válidos. " + nota_f)
    r = pd.DataFrame([inc, dup, inv, lat, glob_cruces, cob], columns=COLUMNAS_CALIDAD)
    return _estado(r, r[r.alcance.eq("filtrado")].denominador.eq(0).all())


# ---------------------------------------------------------------- figuras

def _vacia(mensaje="Sin datos"):
    """entrada: mensaje opcional
    desc: crea una figura sin series con una anotación
    salida: go.Figure vacío"""
    fig = go.Figure()
    fig.add_annotation(text=mensaje, x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False,
                       font=dict(size=20, color=PALETA["neutro"]))
    fig.update_layout(template="plotly_white", xaxis=dict(visible=False), yaxis=dict(visible=False), height=300,
                      annotations=list(fig.layout.annotations) + [_pie()])
    return fig


def _pie():
    """entrada: ninguna
    desc: crea la nota de fuente al pie de cada figura
    salida: diccionario de anotación"""
    return dict(text=NOTA_FUENTE, x=0, y=-0.2, xref="paper", yref="paper", showarrow=False,
                xanchor="left", font=dict(size=10, color=PALETA["neutro"]))


def _marco(fig, titulo, subtitulo, alto=460):
    """entrada: figura, título con hallazgo, subtítulo y alto
    desc: aplica título, subtítulo, separadores es-CL y nota de fuente
    salida: la misma figura"""
    fig.update_layout(title=dict(text=f"<b>{titulo}</b><br><sup>{subtitulo}</sup>", x=0, xanchor="left"),
                      template="plotly_white", separators=",.", height=alto,
                      margin=dict(l=70, r=30, t=105, b=90),
                      annotations=list(fig.layout.annotations) + [_pie()])
    return fig


def _periodo_utc(k):
    """entrada: DataFrame de KPI con inicio y ultima_hora
    desc: resume el período UTC cubierto
    salida: texto con fechas ISO"""
    a, b = k.inicio.min(), k.ultima_hora.max()
    return f"{a:%Y-%m-%d} a {b:%Y-%m-%d} UTC"


def _denominador(k):
    """entrada: DataFrame de KPI con validas y esperadas
    desc: resume el denominador de cobertura
    salida: texto con horas válidas de esperadas"""
    return f"{fmt_es(k.validas.sum(), 0)} de {fmt_es(k.esperadas.sum(), 0)} sector-horas válidas"


def _sel(kpi_df, nombre):
    """entrada: DataFrame de KPI y nombre de KPI
    desc: selecciona un KPI y la frecuencia total si hay varias
    salida: DataFrame con una fila por sector"""
    d = kpi_df[kpi_df.kpi.eq(nombre)] if len(kpi_df) else kpi_df
    if len(d) and "total" in set(d.periodo):
        d = d[d.periodo.eq("total")]
    return d


def fig_continuidad(kpi_df):
    """entrada: salida de kpi_vista con continuidad por período
    desc: línea con banda inferior-superior, meta 99,5 y huecos sin interpolar
    salida: go.Figure con el hallazgo en el título"""
    d = _sel(kpi_df, "continuidad") if len(kpi_df) else kpi_df
    if len(d) == 0:
        return _vacia()
    d = d[d.kpi.eq("continuidad")].sort_values(["sector_id", "periodo"])
    fig = go.Figure()
    unico = d.sector_id.nunique() == 1
    for sec, x in d.groupby("sector_id"):
        y = x.valor.astype(float)
        if unico:
            fig.add_trace(go.Scatter(x=x.periodo, y=x.superior_pct.astype(float), mode="lines", line=dict(width=0),
                                     hoverinfo="skip", showlegend=False, connectgaps=False))
            fig.add_trace(go.Scatter(x=x.periodo, y=x.inferior_pct.astype(float), mode="lines", line=dict(width=0),
                                     fill="tonexty", fillcolor="rgba(31,111,178,0.15)", connectgaps=False,
                                     name="rango por horas ausentes", hoverinfo="skip"))
        col = [PALETA["alerta"] if v < META_CONTINUIDAD else PALETA["acento" if unico else "neutro"] for v in y.fillna(100)]
        fig.add_trace(go.Scatter(x=x.periodo, y=y, mode="lines+markers", name=str(sec), connectgaps=False,
                                 line=dict(color=PALETA["acento" if unico else "neutro"], width=2 if unico else 1),
                                 marker=dict(color=col, size=8 if unico else 4),
                                 customdata=np.c_[x.cobertura_pct.astype(float), x.estado],
                                 hovertemplate="%{x}<br>continuidad %{y:.2f} %<br>cobertura %{customdata[0]:.1f} %"
                                               "<br>%{customdata[1]}<extra>" + str(sec) + "</extra>"))
    fig.add_hline(y=META_CONTINUIDAD, line_dash="dash", line_color=PALETA["neutro"],
                  annotation_text="meta 99,5 %", annotation_position="bottom right")
    v = d.dropna(subset=["valor"])
    sin = int(d.valor.isna().sum())
    if v.empty:
        return _vacia("Sin datos de continuidad en el filtro")
    peor = v.loc[v.valor.astype(float).idxmin()]
    bajo = int(v.valor.astype(float).lt(META_CONTINUIDAD).sum())
    titulo = (f"Continuidad bajo la meta en {bajo} de {len(v)} puntos, mínimo {fmt_es(peor.valor, 2)} % "
              f"en {peor.periodo}" + ("" if unico else f" ({peor.sector_id})"))
    sub = (f"Continuidad ponderada por conexiones, % · {_periodo_utc(d)} · {_denominador(d)} · "
           f"{sin} períodos sin datos como hueco")
    fig.update_yaxes(title="Continuidad (%)")
    fig.update_xaxes(type="category", title="Período UTC")
    return _marco(fig, titulo, sub)


def fig_cobertura(kpi_df, umbral=UMBRAL_COBERTURA):
    """entrada: salida de kpi_vista y umbral de cobertura
    desc: barras horizontales de cobertura de continuidad por sector con referencia al umbral
    salida: go.Figure ordenado de menor a mayor cobertura"""
    d = kpi_df[kpi_df.kpi.eq("continuidad")] if len(kpi_df) else kpi_df
    if len(d) == 0:
        return _vacia()
    s = d.groupby("sector_id")[["validas", "esperadas"]].sum()
    s["cob"] = 100 * s.validas / s.esperadas.where(s.esperadas.ne(0))
    s = s.sort_values("cob", ascending=False)
    bajo = s.cob.lt(umbral)
    fig = go.Figure(go.Bar(
        x=s.cob, y=s.index, orientation="h",
        marker_color=np.where(bajo, PALETA["alerta"], PALETA["neutro"]),
        text=[f"{fmt_es(v, 1)} % ({fmt_es(a, 0)} de {fmt_es(b, 0)} h)" for v, a, b in zip(s.cob, s.validas, s.esperadas)],
        textposition="outside", cliponaxis=False,
        hovertemplate="%{y}<br>cobertura %{x:.2f} %<extra></extra>"))
    fig.add_vline(x=umbral, line_dash="dash", line_color=PALETA["alerta"], annotation_text=f"umbral {umbral} %")
    fig.update_xaxes(range=[0, 118], title="Cobertura de continuidad (%)")
    fig.update_yaxes(categoryorder="array", categoryarray=list(s.index), autorange="reversed")
    minimo = s.cob.idxmin()
    titulo = (f"{int(bajo.sum())} de {len(s)} sectores bajo {umbral} % de cobertura, "
              f"mínimo {fmt_es(s.cob.min(), 1)} % en {minimo}")
    sub = f"Horas válidas sobre esperadas, % · {_periodo_utc(d)} · {_denominador(d)}"
    return _marco(fig, titulo, sub, alto=max(420, 22 * len(s) + 170))


def _barras_sector(fig, d, fila, col, unidad, destacar=3):
    """entrada: figura, KPI por sector, posición del subgráfico, unidad y cuántos destacar
    desc: agrega barras horizontales desde cero con los mayores valores en acento
    salida: ninguna, modifica la figura"""
    d = d.dropna(subset=["valor"]).sort_values("valor", ascending=False)
    color = [PALETA["acento"] if i < destacar else PALETA["neutro"] for i in range(len(d))]
    fig.add_trace(go.Bar(x=d.valor.astype(float), y=d.sector_id, orientation="h", marker_color=color,
                         text=[fmt_es(v, 2) for v in d.valor], textposition="outside", cliponaxis=False,
                         hovertemplate="%{y}<br>%{x:.3f} " + unidad + "<extra></extra>", showlegend=False),
                  row=fila, col=col)
    fig.update_yaxes(categoryorder="array", categoryarray=list(d.sector_id), autorange="reversed", row=fila, col=col)
    fig.update_xaxes(rangemode="tozero", title=unidad, row=fila, col=col)


def fig_energia(kpi_df):
    """entrada: salida de kpi_vista con periodo total por sector
    desc: dos gráficos pequeños, intensidad (kWh/m³) y costo (CLP/m³), sin eje doble
    salida: go.Figure, costo fuera de alcance se anota y no se dibuja como cero"""
    if len(kpi_df) == 0:
        return _vacia()
    i, c = _sel(kpi_df, "intensidad"), _sel(kpi_df, "costo")
    fig = make_subplots(rows=1, cols=2, shared_yaxes=False, horizontal_spacing=0.18,
                        subplot_titles=("Intensidad energética (kWh/m³)", "Costo de energía (CLP/m³)"))
    _barras_sector(fig, i, 1, 1, "kWh/m³")
    ok_c = c.dropna(subset=["valor"]) if len(c) else c
    if len(ok_c):
        _barras_sector(fig, ok_c, 1, 2, "CLP/m³")
    else:
        fig.add_annotation(text="Fuera de alcance: hay tarifa solo de agosto a diciembre", x=0.5, y=0.5,
                           xref="x2 domain", yref="y2 domain", showarrow=False, font=dict(color=PALETA["neutro"]))
        fig.update_xaxes(visible=False, row=1, col=2)
        fig.update_yaxes(visible=False, row=1, col=2)
    vi = i.dropna(subset=["valor"])
    if vi.empty:
        return _vacia("Sin datos de intensidad en el filtro")
    top = vi.loc[vi.valor.astype(float).idxmax()]
    titulo = f"{top.sector_id} tiene la mayor intensidad, {fmt_es(top.valor, 3)} kWh/m³ entre {vi.sector_id.nunique()} sectores"
    sub = f"kWh por m³ de salida y CLP por m³ · {_periodo_utc(i)} · {_denominador(i)} · destacados los 3 mayores"
    return _marco(fig, titulo, sub, alto=max(460, 22 * vi.sector_id.nunique() + 190))


def fig_volumenes(kpi_df):
    """entrada: salida de kpi_vista con periodo total por sector
    desc: barras de diferencia entrada-salida en porcentaje de la entrada, desde cero
    salida: go.Figure con los 3 mayores en acento"""
    d = _sel(kpi_df, "diferencia") if len(kpi_df) else kpi_df
    if len(d) == 0 or d.valor.isna().all():
        return _vacia("Sin datos de diferencia de volúmenes en el filtro")
    fig = make_subplots(rows=1, cols=1)
    _barras_sector(fig, d, 1, 1, "% de la entrada")
    top = d.loc[d.valor.astype(float).idxmax()]
    titulo = f"{top.sector_id} pierde {fmt_es(top.valor, 1)} % del volumen de entrada, el mayor de {d.sector_id.nunique()} sectores"
    sub = f"(entrada - salida) / entrada, % · {_periodo_utc(d)} · {_denominador(d)} · destacados los 3 mayores"
    return _marco(fig, titulo, sub, alto=max(460, 22 * d.sector_id.nunique() + 170))


def fig_ranking(rank_df):
    """entrada: salida de ranking
    desc: barras horizontales de puntaje con los 3 primeros en acento y baja cobertura rotulada
    salida: go.Figure ordenado por posición"""
    if len(rank_df) == 0:
        return _vacia()
    r = rank_df.copy()
    ok = r[r.puntaje.notna()].sort_values("posicion")
    sin = r[r.puntaje.isna()].sort_values("sector_id")
    if ok.empty and len(sin):
        etiq = [("baja cobertura (" + fmt_es(c, 1) + " % · " + str(t) + ")") if not e else "sin datos"
                for c, e, t in zip(sin.cobertura_pct, sin.elegible_umbral, sin.tipo_inspeccion)]
        fig = go.Figure(go.Bar(
            x=sin.cobertura_pct.fillna(0).astype(float), y=sin.sector_id, orientation="h",
            marker_color=PALETA["ausente"], marker_line=dict(color=PALETA["alerta"], width=1.5),
            text=etiq, textposition="outside", cliponaxis=False, name="sin ranking",
            hovertemplate="%{y}<br>cobertura %{x:.1f} %<extra></extra>"))
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(range=[0, 105], tickvals=[0, 20, 40, 60, 80, 100], title="Cobertura analítica (%)")
        return _marco(fig, f"{len(sin)} sector(es) fuera del ranking por baja cobertura",
                      "Se muestra cobertura en lugar de puntaje para mantener consistencia con la tabla inferior",
                      alto=max(320, 32 * len(sin) + 170))
    brecha = r.criterio.iloc[0] == "brecha"
    unidad = "pp bajo la meta" if brecha else "percentil promedio (0 a 100)"
    color = [PALETA["acento"] if p <= 3 else PALETA["neutro"] for p in ok.posicion]
    fig = go.Figure(go.Bar(
        x=ok.puntaje.astype(float), y=ok.sector_id, orientation="h", marker_color=color,
        text=[f"{fmt_es(v, 1)}  ({t})" for v, t in zip(ok.puntaje, ok.tipo_inspeccion)], textposition="outside",
        cliponaxis=False, hovertemplate="%{y}<br>puntaje %{x:.2f}<extra></extra>", name="ranking"))
    if len(sin):
        etiq = [("baja cobertura (" + fmt_es(c, 1) + " %)") if not e else "sin datos"
                for c, e in zip(sin.cobertura_pct, sin.elegible_umbral)]
        fig.add_trace(go.Scatter(x=[0] * len(sin), y=sin.sector_id, mode="text", text=etiq, textposition="middle right",
                                 textfont=dict(color=PALETA["alerta"]), name="sin ranking", hoverinfo="skip"))
    orden = list(ok.sector_id) + list(sin.sector_id)
    fig.update_yaxes(categoryorder="array", categoryarray=orden, autorange="reversed")
    fig.update_xaxes(rangemode="tozero", title=unidad)
    top = ", ".join(ok.sector_id.head(3))
    titulo = f"{top} encabezan la prioridad de inspección entre {len(ok)} sectores evaluados"
    sub = (f"Puntaje por criterio {r.criterio.iloc[0]}, {unidad} · cobertura mínima {fmt_es(r.cobertura_pct.min(), 1)} % "
           f"· {len(sin)} sectores sin ranking")
    return _marco(fig, titulo, sub, alto=max(460, 22 * len(r) + 170))


def fig_calidad(metricas_df):
    """entrada: salida de metricas_calidad
    desc: barras de las 6 métricas con rótulo numerador de denominador
    salida: go.Figure, alerta si el defecto supera 5 % o la cobertura baja de 90 %"""
    if len(metricas_df) == 0:
        return _vacia()
    m = metricas_df.copy()
    bueno_alto = m.metrica.eq("cobertura_analitica")
    etiqueta = np.where(bueno_alto, m.metrica + " (más alto es mejor)", m.metrica)
    alerta = np.where(bueno_alto, m.valor_pct.lt(UMBRAL_ALERTA_COBERTURA), m.valor_pct.ge(UMBRAL_ALERTA_DEFECTO))
    texto = [f"{fmt_es(n, 0)} de {fmt_es(d, 0)} ({fmt_es(v, 2)} %)" if d > 0 else "Sin datos"
             for n, d, v in zip(m.numerador, m.denominador, m.valor_pct)]
    fig = go.Figure(go.Bar(x=m.valor_pct.astype(float), y=etiqueta, orientation="h", text=texto, textposition="outside",
                           cliponaxis=False, marker_color=np.where(alerta, PALETA["alerta"], PALETA["neutro"]),
                           hovertemplate="%{y}<br>%{x:.2f} %<extra></extra>"))
    fig.update_xaxes(range=[0, 105], tickvals=[0, 20, 40, 60, 80, 100], title="% (cada métrica con su propio denominador)")
    fig.update_yaxes(autorange="reversed")
    peor = m[~bueno_alto & m.valor_pct.notna()]
    if peor.empty:
        return _vacia("Sin datos de calidad en el filtro")
    p = peor.loc[peor.valor_pct.idxmax()]
    titulo = f"{p.metrica} es la métrica con más defecto, {fmt_es(p.valor_pct, 2)} % ({fmt_es(p.numerador, 0)} de {fmt_es(p.denominador, 0)})"
    sub = f"Tasas en % · alerta si defecto ≥ {UMBRAL_ALERTA_DEFECTO:g} % o cobertura < {UMBRAL_ALERTA_COBERTURA:g} % · alcance en la tabla"
    return _marco(fig, titulo, sub, alto=430)


def mapa_calor(calendario, politica="B", variable="minutos_interrupcion", sectores=None, desde=None,
               hasta=None, grano="dia", datos=None):
    """entrada: calendario, política, variable, filtros, grano y datos ya calculados
    desc: mapa sector por día solo con horas válidas, celdas ausentes con ∅ e inválidas con ×
    salida: go.Figure, los ceros reales se pintan en la escala y no como ausentes"""
    d = datos if datos is not None else datos_mapa_calor(calendario, politica, variable, sectores, desde, hasta, grano)
    if len(d) == 0:
        return _vacia()
    v = d.valor.astype(float).where(d.estado_celda.eq("con dato"))
    z = d.assign(z=v).pivot(index="sector_id", columns="periodo", values="z")
    est = d.pivot(index="sector_id", columns="periodo", values="estado_celda").reindex(index=z.index, columns=z.columns)
    hv = d.assign(t=d.apply(lambda r: _hover_celda(r), axis=1)).pivot(
        index="sector_id", columns="periodo", values="t").reindex(index=z.index, columns=z.columns)
    unidad = d.unidad.iloc[0]
    escala = [[0, "#FFF5F0"], [1, PALETA["alerta"]]] if variable == "minutos_interrupcion" else [[0, "#EAF2FA"], [1, PALETA["acento"]]]
    fig = go.Figure(go.Heatmap(z=z.values, x=z.columns, y=z.index, colorscale=escala, zmin=0, hovertext=hv.values,
                               hoverinfo="text", colorbar=dict(title=unidad), xgap=0, ygap=0))
    for etiqueta, simb, tono in (("ausente", "∅", PALETA["ausente"]), ("inválida", "×", "#C9C9C9")):
        mk = est.eq(etiqueta)
        if mk.values.any():
            fig.add_trace(go.Heatmap(z=np.where(mk.values, 1.0, np.nan), x=z.columns, y=z.index, showscale=False,
                                     colorscale=[[0, tono], [1, tono]], hoverinfo="skip", name=etiqueta))
            ys, xs = np.where(mk.values)
            fig.add_trace(go.Scatter(x=z.columns[xs], y=z.index[ys], mode="markers+text", text=simb, name=f"{simb} {etiqueta}",
                                     marker=dict(opacity=0, size=7), textfont=dict(size=8, color="#555555"),
                                     hovertext=hv.values[ys, xs], hoverinfo="text"))
    n, na, ni = len(d), int(d.estado_celda.eq("ausente").sum()), int(d.estado_celda.eq("inválida").sum())
    fig.update_yaxes(autorange="reversed", categoryorder="array", categoryarray=list(z.index), type="category")
    fig.update_xaxes(type="category" if grano == "semana" else "date",
                     title={"semana": "Inicio de la semana UTC", "hora": "Hora UTC"}.get(grano, "Fecha UTC"))
    cel = {"semana": "sector-semana", "hora": "sector-hora"}.get(grano, "sector-día")
    he, ha = int(d.horas_esperadas.sum()), int(d.horas_ausentes.sum())
    titulo = (f"{fmt_es(ha, 0)} de {fmt_es(he, 0)} horas sin lectura, {na} celdas {cel} totalmente ausentes (∅) "
              f"y {ni} con solo lecturas inválidas (×)")
    sub = (f"{NOMBRE_VARIABLE[variable]}, {unidad} · solo horas válidas, política {politica} · "
           f"{fmt_es(d.horas_validas.sum(), 0)} de {fmt_es(he, 0)} horas válidas · {fmt_es(n, 0)} celdas")
    return _marco(fig, titulo, sub, alto=max(460, 18 * z.shape[0] + 200))


def _hover_celda(r):
    """entrada: fila del mapa con estado y conteos de horas
    desc: arma el texto de ayuda distinguiendo valor, ausente e inválida
    salida: texto para el hover"""
    base = f"{r.sector_id} · {r.periodo}<br>"
    if r.estado_celda == "ausente":
        return base + f"ausente ({r.horas_ausentes} de {r.horas_esperadas} h)"
    if r.estado_celda == "inválida":
        return base + f"inválida ({r.horas_invalidas} h inválidas, {r.horas_ausentes} ausentes de {r.horas_esperadas} h)"
    return (base + f"{fmt_es(r.valor, 2)} {r.unidad}<br>{r.horas_validas} válidas, {r.horas_ausentes} ausentes, "
            f"{r.horas_invalidas} inválidas de {r.horas_esperadas} h")
