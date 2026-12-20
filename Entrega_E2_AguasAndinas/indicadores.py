"""Cálculo único para notebook, exportación y tablero. Datos horarios en UTC."""
import numpy as np
import pandas as pd

KPI = {
    "continuidad": ("KPI-01", "%"),
    "diferencia": ("KPI-02", "%"),
    "intensidad": ("KPI-03", "kWh/m³"),
    "costo": ("KPI-04", "CLP/m³"),
    "presion_baja": ("KPI-06", "%"),
    "exposicion": ("KPI-07", "conexión-minuto"),
}
UMBRAL_BAR = 2.5


def razon(n, d):
    return n / d.where(d.ne(0))


def calcular_kpi(calendario, politica="B", *, periodo="total", por_sector=True,
                 sectores=None, desde=None, hasta=None):
    """Filtros [desde,hasta) UTC. 'semana' etiqueta el lunes de la semana UTC."""
    if politica not in ("A", "B") or periodo not in ("total", "mes", "semana"):
        raise ValueError("Política A/B y período total/mes/semana")
    c = calendario
    if sectores is not None:
        c = c.loc[c.sector_id.isin(sectores)]
    if desde is not None:
        c = c.loc[c.fecha.ge(pd.to_datetime(desde, utc=True))]
    if hasta is not None:
        c = c.loc[c.fecha.lt(pd.to_datetime(hasta, utc=True))]
    grupos = c[["sector_id", "fecha"]].copy()
    if not por_sector:
        grupos["sector_id"] = "Todos"
    grupos["periodo"] = "total"
    if periodo == "mes":
        grupos["periodo"] = c.mes
    if periodo == "semana":
        lunes = c.fecha.dt.normalize() - pd.to_timedelta(c.fecha.dt.weekday, unit="D")
        grupos["periodo"] = lunes.dt.strftime("%Y-%m-%d")
    claves = [grupos.sector_id, grupos.periodo]
    fechas = grupos.groupby(claves).fecha.agg(inicio="min", ultima_hora="max")
    peso = c.conexiones.astype(float)
    peso = peso.where(peso.gt(0) & peso.mod(1).eq(0))
    exposicion = c.minutos_interrupcion * peso
    tiempo = 60 * peso
    componentes = {
        "continuidad": (tiempo - exposicion, tiempo),
        "diferencia": (c.volumen_entrada_m3 - c.volumen_salida_m3, c.volumen_entrada_m3),
        "intensidad": (c.energia_kwh, c.volumen_salida_m3),
        "costo": (c.costo_clp, c.volumen_salida_m3),
        "presion_baja": (c.presion_bar.lt(UMBRAL_BAR), pd.Series(1, index=c.index)),
        "exposicion": (exposicion, pd.Series(np.nan, index=c.index)),
    }
    piezas = []
    for k, (num, den) in componentes.items():
        codigo, unidad = KPI[k]
        aplica = c.mes.between("2025-08", "2025-12") if k == "costo" else c.fecha.notna()
        ok = (aplica & c[f"elegible_{politica}_{k}"]).fillna(False).astype(bool)
        datos = pd.DataFrame({
            "esperadas": aplica.astype(int), "validas": ok.astype(int),
            "ausentes": (aplica & c.lecturas.eq(0)).astype(int),
            "numerador": num.astype(float).where(ok),
            "denominador": den.astype(float).where(ok),
        })
        if k == "continuidad":
            datos["tiempo_esperado"] = tiempo
            datos["pesos_faltantes"] = peso.isna().astype(int)
        s = datos.groupby(claves).sum(min_count=1).join(fechas)
        s["invalidas"] = s.esperadas - s.validas - s.ausentes
        s["valor"] = s.numerador if k == "exposicion" else razon(s.numerador, s.denominador)
        if unidad == "%":
            s["valor"] *= 100
        s["cobertura_pct"] = 100 * razon(s.validas, s.esperadas)
        if k == "continuidad":
            total = s.tiempo_esperado.where(s.pesos_faltantes.eq(0))
            # Solo para los límites: ninguna observación aporta cero tiempo conocido.
            disponible = s.numerador.fillna(0)
            conocido = s.denominador.fillna(0)
            s["cobertura_ponderada_pct"] = 100 * razon(conocido, total)
            s["inferior_pct"] = 100 * razon(disponible, total)
            s["superior_pct"] = 100 * razon(disponible + total - conocido, total)
            if periodo == "mes" and por_sector:
                s["meta"] = c.meta.groupby(claves).first()
            else:
                s["meta"] = np.nan
            s["brecha_pp"] = s.valor - s.meta
        s["estado"] = np.select([s.esperadas.eq(0), s.valor.isna()],
                                ["Fuera de alcance", "Sin datos"], default="OK")
        s["kpi"], s["id"], s["unidad"] = k, codigo, unidad
        s["politica"], s["frecuencia"] = politica, periodo
        piezas.append(s.reset_index())
    salida = pd.concat(piezas, ignore_index=True)
    salida.attrs["estado"] = "Sin datos" if salida.valor.isna().all() else "OK"
    return salida


def comparar(globales, resultado):
    """Una fila por KPI. Fuera de alcance no cuenta como exclusión de calidad."""
    campos = ["validas", "numerador", "denominador", "valor", "cobertura_pct",
              "cobertura_ponderada_pct", "inferior_pct", "superior_pct"]
    claves = ["id", "kpi", "unidad", "esperadas", "ausentes"]
    a, b = [globales.loc[globales.politica.eq(p), claves + campos] for p in "AB"]
    t = a.merge(b, on=claves, suffixes=("_A", "_B"), validate="1:1")
    t["recibidas"] = len(resultado.crudo)
    t["copias_retiradas"] = len(resultado.copias_retiradas)
    h = resultado.deduplicado
    t["deduplicadas"] = len(h)
    t["fuera_alcance"] = np.where(t.kpi.eq("costo"), h.lote.ne("ampliacion").sum(), 0)
    for p in "AB":
        t["exclusiones_" + p] = t.deduplicadas - t.fuera_alcance - t["validas_" + p]
    t["diferencia_B_A"] = t.valor_B - t.valor_A
    t["unidad_diferencia"] = t.unidad.replace({"%": "pp"})
    t["relativa_pct"] = 100 * razon(t.diferencia_B_A, t.valor_A)
    for campo in ("numerador", "denominador", "validas"):
        t["delta_" + campo] = t[campo + "_B"] - t[campo + "_A"]
    return t
