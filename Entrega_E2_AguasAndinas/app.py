"""Tablero Streamlit V2 de la E2. Ejecutar con: streamlit run app.py desde esta carpeta."""
import datetime as dt

import pandas as pd
import streamlit as st

import visualizaciones as viz

VERSION = "V2"
DECISION = ("Priorizar tres sectores para inspección considerando continuidad, diferencia de volúmenes "
            "(entrada menos salida), energía y confiabilidad de medición, separando la evidencia operacional "
            "de la incertidumbre de los sensores.")
COLS_KPI = ["sector_id", "periodo", "kpi", "id", "unidad", "valor", "numerador", "denominador", "esperadas",
            "validas", "ausentes", "invalidas", "cobertura_pct", "estado", "politica"]
COLS_CAL = ["metrica", "numerador", "denominador", "valor_pct", "alcance", "estado", "nota"]
CRITERIOS = {"percentiles": "Percentiles (decisión D-02 de la E1)", "brecha": "Brecha contra la meta"}
COLS_TELEMETRIA = (["sector_id_enlace", "fecha_hora_utc_enlace", "reglas_fallidas", "latencia_horas",
                    "_r03_carga_antes_evento", "_r03_carga_despues_corte"]
                   + [f"_r06_nulo_orig_{c}" for c in viz.CAMPOS_CRITICOS])

st.set_page_config(layout="wide", page_title="Aguas Andinas · Tablero E2")


@st.cache_resource(show_spinner="Cargando calendario sector-hora")
def calendario():
    """entrada: ninguna
    desc: carga una sola vez la grilla sector-hora
    salida: DataFrame del calendario"""
    return viz.cargar_calendario()


@st.cache_resource(show_spinner="Cargando telemetría preparada")
def telemetria():
    """entrada: ninguna
    desc: carga una sola vez las columnas de telemetría que usa el tablero
    salida: DataFrame con las columnas de calidad"""
    return viz.cargar_telemetria(columnas=COLS_TELEMETRIA)


@st.cache_data(show_spinner=False)
def kpi(politica, periodo, sectores, desde, hasta, por_sector):
    """entrada: filtros hashables del tablero
    desc: llama a kpi_vista con caché
    salida: DataFrame de KPI"""
    return viz.kpi_vista(calendario(), politica, periodo, list(sectores), desde, hasta, por_sector)


@st.cache_data(show_spinner=False)
def rank(politica, criterio, umbral, desde, hasta, sectores):
    """entrada: filtros hashables del tablero
    desc: llama a ranking con caché
    salida: DataFrame del ranking"""
    return viz.ranking(calendario(), politica, criterio, umbral, desde, hasta, list(sectores))


@st.cache_data(show_spinner=False)
def mapa(politica, variable, sectores, desde, hasta, grano):
    """entrada: filtros hashables del tablero
    desc: llama a datos_mapa_calor con caché
    salida: DataFrame largo del mapa"""
    return viz.datos_mapa_calor(calendario(), politica, variable, list(sectores), desde, hasta, grano)


@st.cache_data(show_spinner=False)
def calidad(politica, sectores, desde, hasta):
    """entrada: filtros hashables del tablero
    desc: llama a metricas_calidad con caché
    salida: DataFrame de 6 métricas"""
    return viz.metricas_calidad(calendario(), telemetria(), politica, list(sectores), desde, hasta)


def mostrar_tabla(df, nombre, clave):
    """entrada: tabla visible, nombre de la vista y clave del widget
    desc: muestra la tabla con formato es-CL y ofrece su descarga en CSV
    salida: ninguna, dibuja en la página"""
    if df.empty:
        st.info("Sin datos")
        return
    estilo = df.style.format(thousands=".", decimal=",", precision=2, na_rep="Sin datos")
    st.dataframe(estilo, width="stretch", hide_index=True)
    archivo = f"{nombre}_{politica}_{f_desde}_{f_hasta}.csv"
    st.download_button("Descargar CSV de esta tabla", viz.a_csv(df), archivo, "text/csv", key=f"dl_{clave}")


def leyenda(unidad, k=None):
    """entrada: unidad y tabla de KPI opcional
    desc: escribe la línea de unidad, período UTC, cortes de lote y cobertura
    salida: ninguna, dibuja en la página"""
    cob = ""
    if k is not None and len(k) and k.esperadas.sum() > 0:
        cob = f" · cobertura {viz.fmt_es(100 * k.validas.sum() / k.esperadas.sum(), 1)} % ({viz.fmt_es(k.validas.sum(), 0)} de {viz.fmt_es(k.esperadas.sum(), 0)} sector-horas)"
    st.caption(f"{unidad} · {f_desde} a {f_hasta} UTC · {viz.texto_cortes(calendario(), sectores, desde, hasta)}{cob}")


def sin_datos():
    """entrada: ninguna
    desc: avisa que el filtro no deja datos
    salida: ninguna, dibuja en la página"""
    st.info("Sin datos")


def tarjeta(columna, fila):
    """entrada: columna de Streamlit y fila de KPI global
    desc: dibuja una ficha con valor, unidad y cobertura, o la razón de que no haya valor
    salida: ninguna, dibuja en la página"""
    nombre = f"{fila.id} {viz.NOMBRE_KPI[fila.kpi]}"
    if fila.estado == "Fuera de alcance":
        columna.metric(nombre, "Fuera de alcance", "sin tarifa fuera de agosto a diciembre", delta_color="off")
    elif fila.estado == "Sin datos":
        columna.metric(nombre, "Sin datos", f"cobertura {viz.fmt_es(fila.cobertura_pct, 1)} %", delta_color="off")
    else:
        dec = 0 if fila.kpi == "exposicion" else 3 if fila.kpi == "intensidad" else 2
        columna.metric(nombre, f"{viz.fmt_es(fila.valor, dec)} {fila.unidad}",
                       f"cobertura {viz.fmt_es(fila.cobertura_pct, 1)} %", delta_color="off")


# ---------------------------------------------------------------- encabezado y filtros

st.title(f"Aguas Andinas · Tablero E2 {VERSION}")
st.markdown(f"**Decisión de negocio.** {DECISION}")
st.caption(f"Versión {VERSION} · Datos 100 % simulados con fines docentes · Fechas en UTC · "
           "Las metas y presiones son supuestos del curso")

cal = calendario()
todos = sorted(cal.sector_id.unique())
with st.sidebar:
    st.header("Filtros")
    preset_periodo = st.radio(
        "Período rápido",
        ["Todo 2025", "Ago–Dic 2025 (con tarifas)", "Personalizado"],
        index=0,
    )
    if preset_periodo == "Todo 2025":
        rango = (dt.date(2025, 1, 1), dt.date(2025, 12, 31))
    elif preset_periodo == "Ago–Dic 2025 (con tarifas)":
        rango = (dt.date(2025, 8, 1), dt.date(2025, 12, 31))
    else:
        rango = st.date_input(
            "Período UTC (desde y hasta, inclusive)",
            (dt.date(2025, 1, 1), dt.date(2025, 12, 31)),
            min_value=dt.date(2025, 1, 1),
            max_value=dt.date(2025, 12, 31),
        )

    modo_sector = st.radio("Selección de sectores", ["Todos / Varios", "Un sector"], horizontal=True)
    if modo_sector == "Un sector":
        sectores = (st.selectbox("Sector", todos, index=0),)
    else:
        with st.expander("Elegir sectores (por defecto los 30)", expanded=False):
            sectores = tuple(st.multiselect("Sectores", todos, default=todos))

    politica = st.radio("Política de elegibilidad", ["B", "A"], horizontal=True)
    st.caption("A conservadora, B por indicador, ver INTEGRACION.md")
    frecuencia = st.selectbox("Frecuencia", ["mes", "semana", "total"], index=0)
    umbral = int(st.number_input("Umbral de cobertura (%)", min_value=0, max_value=100, value=viz.UMBRAL_COBERTURA, step=5))
    criterio = st.selectbox("Criterio de ranking", list(CRITERIOS), format_func=CRITERIOS.get)

sel = list(rango) if isinstance(rango, (tuple, list)) else [rango]
d0, d1 = (sel[0], sel[-1]) if sel else (None, None)
vacio = (not sectores) or d0 is None or d0 > d1
desde = d0.isoformat() if d0 else "2025-01-01"
hasta = ((d1 + dt.timedelta(days=1)).isoformat() if d1 else "2026-01-01")
f_desde, f_hasta = (d0.isoformat(), d1.isoformat()) if d0 else ("", "")
if vacio:
    st.warning("El filtro no deja datos: elija al menos un sector y un período válido")

tabs = st.tabs(["Resumen ejecutivo", "Continuidad y cobertura", "Mapa de calor", "Energía y volúmenes",
                "Ranking", "Diagnóstico de calidad"])

# ---------------------------------------------------------------- resumen ejecutivo
with tabs[0]:
    if vacio:
        sin_datos()
    else:
        glob = kpi(politica, "total", sectores, desde, hasta, False)
        leyenda("6 KPI agregados de todos los sectores elegidos", glob[glob.kpi.eq("continuidad")])
        st.subheader("Indicadores de negocio")
        filas = list(glob.itertuples())
        for ini in (0, 3):
            for col, fila in zip(st.columns(3), filas[ini:ini + 3]):
                tarjeta(col, fila)
        st.caption("Cobertura: sector-horas válidas sobre esperadas de cada indicador. El costo solo existe de agosto a diciembre")
        st.subheader("Calidad de datos")
        cal_df = calidad(politica, sectores, desde, hasta)
        cols = st.columns(3)
        for col, m in zip(cols, ["cobertura_analitica", "invalidez", "latencia_excesiva"]):
            f = cal_df[cal_df.metrica.eq(m)].iloc[0]
            col.metric(m.replace("_", " "), f"{viz.fmt_es(f.valor_pct, 2)} %",
                       f"{viz.fmt_es(f.numerador, 0)} de {viz.fmt_es(f.denominador, 0)}", delta_color="off")
        st.subheader("Tres sectores para inspección")
        top = rank(politica, criterio, umbral, desde, hasta, sectores)
        top3 = viz.tabla_visible(top[top.posicion.le(3)], ["posicion", "sector_id", "nombre_sector", "continuidad",
                                                           "diferencia", "intensidad", "puntaje", "tipo_inspeccion"])
        mostrar_tabla(top3, "resumen_top3", "resumen")
        st.caption(f"Criterio {criterio} · umbral de cobertura {umbral} % · detalle en la pestaña Ranking")

# ---------------------------------------------------------------- continuidad y cobertura
with tabs[1]:
    if vacio:
        sin_datos()
    else:
        serie = kpi(politica, frecuencia, sectores, desde, hasta, False)
        serie_c = serie[serie.kpi.eq("continuidad")]
        leyenda("Continuidad, %", serie_c)
        st.plotly_chart(viz.fig_continuidad(serie_c), width="stretch")
        mostrar_tabla(viz.tabla_visible(serie_c, COLS_KPI + ["inferior_pct", "superior_pct", "meta"]),
                      f"continuidad_{frecuencia}", "cont")
        por_sector = kpi(politica, "total", sectores, desde, hasta, True)
        por_sector_c = por_sector[por_sector.kpi.eq("continuidad")]
        st.divider()
        leyenda("Cobertura de continuidad, % de horas válidas", por_sector_c)
        st.plotly_chart(viz.fig_cobertura(por_sector_c, umbral), width="stretch")
        mostrar_tabla(viz.tabla_visible(por_sector_c.sort_values("cobertura_pct"), COLS_KPI), "cobertura_sector", "cob")

# ---------------------------------------------------------------- mapa de calor
with tabs[2]:
    if vacio:
        sin_datos()
    else:
        c1, c2 = st.columns(2)
        variable = c1.selectbox("Variable", list(viz.VARIABLES_MAPA), format_func=viz.NOMBRE_VARIABLE.get)
        grano = c2.radio("Grano", ["hora", "dia", "semana"], index=1, horizontal=True,
                         format_func=lambda g: {"dia": "día"}.get(g, g))
        # el grano horario muestra cada hora ausente, pero solo para rangos cortos
        dias = (pd.Timestamp(hasta) - pd.Timestamp(desde)).days
        if grano == "hora" and dias > 31:
            st.warning(f"El grano horario admite hasta 31 días y el período elegido tiene {dias}. "
                       "Se muestra por día, acorte el período para ver cada hora.")
            grano = "dia"
        datos = mapa(politica, variable, sectores, desde, hasta, grano)
        leyenda(viz.VARIABLES_MAPA[variable][1])
        st.plotly_chart(viz.mapa_calor(cal, politica, variable, list(sectores), desde, hasta, grano, datos=datos),
                        width="stretch")
        st.caption("Gris con ∅ indica ausente (sin ninguna lectura), gris oscuro con × indica solo lecturas inválidas, "
                   "y un cero real se pinta con el color más claro de la escala")
        mostrar_tabla(viz.tabla_visible(datos), f"mapa_{variable}_{grano}", "mapa")

# ---------------------------------------------------------------- energía y volúmenes
with tabs[3]:
    if vacio:
        sin_datos()
    else:
        por_sector = kpi(politica, "total", sectores, desde, hasta, True)
        ev = por_sector[por_sector.kpi.isin(["intensidad", "costo", "diferencia"])]
        leyenda("kWh/m³, CLP/m³ y % de la entrada", ev)
        st.plotly_chart(viz.fig_energia(por_sector), width="stretch")
        st.plotly_chart(viz.fig_volumenes(por_sector), width="stretch")
        st.caption("Costo fuera de alcance antes de agosto: no hay tarifa y no se rellena con cero")
        mostrar_tabla(viz.tabla_visible(ev, COLS_KPI), "energia_volumenes", "ev")

# ---------------------------------------------------------------- ranking
with tabs[4]:
    if vacio:
        sin_datos()
    else:
        r = rank(politica, criterio, umbral, desde, hasta, sectores)
        leyenda("puntaje de prioridad", kpi(politica, "total", sectores, desde, hasta, False).query("kpi == 'continuidad'"))
        st.plotly_chart(viz.fig_ranking(r), width="stretch")
        st.caption("Sectores con cobertura bajo el umbral quedan señalados y fuera del ranking. "
                   "Tipo de inspección: operación si la medición es confiable, sensor/medición si no lo es")
        mostrar_tabla(viz.tabla_visible(r), f"ranking_{criterio}", "rank")

# ---------------------------------------------------------------- calidad
with tabs[5]:
    if vacio:
        sin_datos()
    else:
        m = calidad(politica, sectores, desde, hasta)
        leyenda("6 métricas de calidad, %")
        st.plotly_chart(viz.fig_calidad(m), width="stretch")
        st.caption("Alcance filtrado: calculado sobre el sector y período elegidos. Alcance global: toda la telemetría, no se puede filtrar")
        mostrar_tabla(viz.tabla_visible(m, COLS_CAL), "calidad", "cal")
