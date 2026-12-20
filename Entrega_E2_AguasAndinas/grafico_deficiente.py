"""Par de gráficos deficiente y corregido para el microcaso de hora ausente (IL3.1).

Uso desde esta carpeta: python grafico_deficiente.py
Desde un notebook: from grafico_deficiente import datos_microcaso, figura_par
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.gridspec import GridSpec

BASE = Path(__file__).resolve().parent
RUTA_CALENDARIO = BASE / "salidas" / "datos" / "calendario_sector_hora.parquet"
RUTA_FIGURAS = BASE / "salidas" / "figuras"

PALETA = {
    "neutro": "#9AA0A6",
    "acento": "#1F6FB2",
    "alerta": "#C8553D",
    "ausente": "#E6E6E6",
}
TEXTO = "#2B2B2B"
META = 99.5
NOTA_FUENTE = "Datos simulados docentes · Caso Aguas Andinas v2 · Fechas UTC"
ERROR_NOMBRADO = "horas ausentes pintadas como 0 (ausencia confundida con interrupción total)"
VALIDA = "observada válida"
INVALIDA = "observada inválida"
AUSENTE = "ausente"


def fmt(valor, decimales=1):
    """entrada: número y cantidad de decimales
    desc: formatea con punto de miles y coma decimal como en Chile
    salida: texto con el número formateado"""
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def cargar_calendario(ruta=RUTA_CALENDARIO):
    """entrada: ruta del parquet del calendario sector-hora
    desc: lee solo las columnas necesarias para el microcaso
    salida: dataframe con una fila por sector-hora"""
    columnas = ["sector_id", "fecha", "mes", "lecturas", "conexiones",
                "minutos_interrupcion", "estado_B_continuidad", "elegible_B_continuidad"]
    cal = pd.read_parquet(ruta, columns=columnas)
    cal["estado_B_continuidad"] = cal["estado_B_continuidad"].astype(str)
    return cal


def elegir_sector_dia(cal):
    """entrada: calendario sector-hora completo
    desc: busca en ago-dic el sector-día con más horas ausentes que aún tenga horas válidas, una inválida y algún corte
    salida: tupla con sector_id y fecha del día (date)"""
    c = cal.loc[cal["mes"] >= "2025-08"].copy()
    c["dia"] = c["fecha"].dt.date
    est = c["estado_B_continuidad"]
    c["aus"] = est.eq(AUSENTE)
    c["inv"] = est.eq(INVALIDA)
    c["val"] = est.eq(VALIDA)
    c["con_corte"] = est.eq(VALIDA) & c["minutos_interrupcion"].fillna(0).gt(0)
    g = c.groupby(["sector_id", "dia"]).agg(
        aus=("aus", "sum"), inv=("inv", "sum"), val=("val", "sum"),
        con_corte=("con_corte", "sum"), mi=("minutos_interrupcion", "sum"))
    cand = g.loc[(g.val >= 6) & (g.inv >= 1) & (g.con_corte >= 1)]
    cand = cand.sort_values(["aus", "mi"], ascending=False)
    sector, dia = cand.index[0]
    return sector, dia


def serie_dia(cal, sector, dia):
    """entrada: calendario, sector_id y día (date o texto)
    desc: extrae las 24 horas UTC del día y calcula la continuidad horaria solo en horas válidas
    salida: dataframe de 24 filas con hora, estado, conexiones y continuidad_h"""
    dia = pd.Timestamp(dia).date()
    s = cal.loc[cal["sector_id"].eq(sector) & cal["fecha"].dt.date.eq(dia)].sort_values("fecha").copy()
    s = s.reset_index(drop=True)
    s["hora"] = s["fecha"].dt.hour
    s["estado"] = s["estado_B_continuidad"]
    s["conexiones"] = s["conexiones"].astype(float)
    mins = s["minutos_interrupcion"].astype(float)
    valida = s["estado"].eq(VALIDA)
    s["continuidad_h"] = (100 * (60 - mins) / 60).where(valida)
    return s[["hora", "fecha", "estado", "conexiones", "minutos_interrupcion", "continuidad_h"]]


def limites_continuidad(df):
    """entrada: dataframe con estado, conexiones y minutos_interrupcion por hora
    desc: calcula cobertura, continuidad observada y límites ponderados por conexiones (0 y 60 min en horas desconocidas)
    salida: diccionario con horas, cobertura, observada, inferior y superior"""
    peso = df["conexiones"].astype(float)
    valida = df["estado"].eq(VALIDA)
    mins = df["minutos_interrupcion"].astype(float).where(valida, 0.0)
    total = (60 * peso).sum()
    conocido = (60 * peso).where(valida, 0.0).sum()
    disponible = ((60 - mins) * peso).where(valida, 0.0).sum()
    return {
        "horas": len(df),
        "validas": int(valida.sum()),
        "ausentes": int(df["estado"].eq(AUSENTE).sum()),
        "invalidas": int(df["estado"].eq(INVALIDA).sum()),
        "cobertura_pct": 100 * valida.sum() / len(df),
        "cobertura_ponderada_pct": 100 * conocido / total,
        "observada_pct": 100 * disponible / conocido if conocido else np.nan,
        "inferior_pct": 100 * disponible / total,
        "superior_pct": 100 * (disponible + total - conocido) / total,
    }


def datos_microcaso():
    """entrada: ninguna
    desc: arma el microcaso de la prueba de José, dos horas de igual peso con una observada sin corte y una ausente
    salida: diccionario con la tabla de dos horas y sus métricas, que da 50, 100 y límites 50 a 100"""
    tabla = pd.DataFrame({
        "hora": [0, 1],
        "estado": [VALIDA, AUSENTE],
        "conexiones": [1000.0, 1000.0],
        "minutos_interrupcion": [0.0, np.nan],
    })
    res = limites_continuidad(tabla)
    res["tabla"] = tabla
    return res


def _fondo(ax):
    """entrada: ejes de matplotlib
    desc: aplica el estilo común sin marco superior ni derecho y con rejilla suave horizontal
    salida: ninguna, modifica los ejes"""
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        ax.spines[lado].set_color(PALETA["neutro"])
    ax.tick_params(colors=TEXTO, labelsize=9)
    ax.grid(axis="y", color="#EDEDED", linewidth=0.8)
    ax.set_axisbelow(True)


def _ejes_hora(ax):
    """entrada: ejes de matplotlib
    desc: deja el eje x con las 24 horas UTC y el eje y con porcentaje de 0 a 105
    salida: ninguna, modifica los ejes"""
    ax.set_xlim(-0.5, 23.5)
    ax.set_xticks(range(0, 24, 2))
    ax.set_xticklabels([f"{h:02d}" for h in range(0, 24, 2)])
    ax.set_ylim(0, 105)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_xlabel("Hora UTC del día", color=TEXTO, fontsize=9)
    ax.set_ylabel("Continuidad horaria (%)", color=TEXTO, fontsize=9)


def dibujar_deficiente(ax, df):
    """entrada: ejes y serie de 24 horas del sector-día
    desc: dibuja el gráfico con el error, la línea cruza las horas ausentes pintadas como 0
    salida: ninguna, modifica los ejes"""
    _fondo(ax)
    y = df["continuidad_h"].fillna(0)
    ax.plot(df["hora"], y, color=PALETA["acento"], linewidth=1.8, marker="o", markersize=4)
    _ejes_hora(ax)
    ax.set_title("Continuidad horaria", loc="left", fontsize=13, fontweight="bold", color=TEXTO)
    ax.text(0.5, 0.5, "DEFICIENTE", transform=ax.transAxes, ha="center", va="center",
            rotation=22, fontsize=44, fontweight="bold", color=PALETA["alerta"], alpha=0.30)
    ax.text(0.0, -0.17, "Error: " + ERROR_NOMBRADO, transform=ax.transAxes, fontsize=8.5,
            color=PALETA["alerta"], ha="left", va="top")


def dibujar_corregido(ax, df, res, sector, dia):
    """entrada: ejes, serie del sector-día, métricas del día, sector y día
    desc: dibuja la línea con huecos, bandas de horas ausentes, marcas de inválidas, banda de límites y meta
    salida: ninguna, modifica los ejes"""
    _fondo(ax)
    _ejes_hora(ax)
    # bandas grises por hora ausente con símbolo
    for _, f in df.loc[df["estado"].eq(AUSENTE)].iterrows():
        ax.axvspan(f["hora"] - 0.5, f["hora"] + 0.5, color=PALETA["ausente"], zorder=0)
        ax.text(f["hora"], 3.5, "∅", ha="center", va="bottom", fontsize=10, color="#6B6B6B", zorder=3)
    # banda de límites del día
    ax.axhspan(res["inferior_pct"], res["superior_pct"], color=PALETA["acento"], alpha=0.12, zorder=1)
    ax.axhline(res["inferior_pct"], color=PALETA["acento"], linewidth=1, linestyle=":", zorder=2)
    ax.axhline(res["superior_pct"], color=PALETA["acento"], linewidth=1, linestyle=":", zorder=2)
    ax.axhline(res["observada_pct"], color=PALETA["acento"], linewidth=1, linestyle="-", alpha=0.6, zorder=2)
    # etiquetas en el margen derecho para no tapar los datos
    for nombre, y, dy, color in [("límite superior", res["superior_pct"], 0.0, PALETA["acento"]),
                                 ("observada", res["observada_pct"], -2.5, PALETA["acento"]),
                                 ("límite inferior", res["inferior_pct"], 0.0, PALETA["acento"])]:
        ax.text(24.0, y + dy, f"{nombre} {fmt(y)}%", ha="left", va="center", fontsize=8.3,
                color=color, clip_on=False)
    # meta
    ax.axhline(META, color=PALETA["alerta"], linewidth=1.3, linestyle="--", zorder=2)
    ax.text(24.0, META + 2.0, "meta 99,5%", ha="left", va="center", fontsize=8.3,
            color=PALETA["alerta"], clip_on=False)
    # línea con huecos, sin interpolar
    ax.plot(df["hora"], df["continuidad_h"], color=PALETA["acento"], linewidth=1.8,
            marker="o", markersize=4.5, zorder=4)
    # horas inválidas con cruz y banda tenue
    for _, f in df.loc[df["estado"].eq(INVALIDA)].iterrows():
        ax.axvspan(f["hora"] - 0.5, f["hora"] + 0.5, color=PALETA["alerta"], alpha=0.10, zorder=0)
        ax.plot(f["hora"], 7, marker="x", color=PALETA["alerta"], markersize=9, markeredgewidth=2, zorder=5)
        ax.text(f["hora"], 13, "× inválida", ha="center", va="bottom", fontsize=7.5, color=PALETA["alerta"])
    titulo = (f"{sector} observó {res['validas']} de {res['horas']} horas: continuidad observada "
              f"{fmt(res['observada_pct'])}%, límites {fmt(res['inferior_pct'])} a {fmt(res['superior_pct'])}%")
    ax.set_title(titulo, loc="left", fontsize=11.5, fontweight="bold", color=TEXTO, pad=36)
    sub = (f"Continuidad horaria (%) · {pd.Timestamp(dia).date()} UTC · cobertura {fmt(res['cobertura_pct'])}%\n"
           f"{res['validas']} horas válidas de {res['horas']} ({res['ausentes']} ausentes, "
           f"{res['invalidas']} inválida) · ponderado por conexiones")
    ax.text(0.0, 1.015, sub, transform=ax.transAxes, fontsize=8.3, color="#555555", ha="left", va="bottom")
    ax.text(0.995, 0.22, "CORREGIDO", transform=ax.transAxes, ha="right", va="bottom",
            fontsize=14, fontweight="bold", color=PALETA["acento"],
            bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=PALETA["acento"], lw=1.8))


def dibujar_microcaso(ax, micro):
    """entrada: ejes y diccionario de datos_microcaso
    desc: dibuja dos celdas de igual peso, una observada y una ausente, con sus métricas en texto
    salida: ninguna, modifica los ejes"""
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4)
    ax.axis("off")
    ax.add_patch(plt.Rectangle((0.2, 1.3), 1.5, 1.5, fc="white", ec=PALETA["acento"], lw=1.5))
    ax.text(0.95, 2.05, "100 %", ha="center", va="center", fontsize=9, color=PALETA["acento"], fontweight="bold")
    ax.text(0.95, 1.0, "hora 1: observada", ha="center", va="top", fontsize=7, color=TEXTO)
    ax.add_patch(plt.Rectangle((1.9, 1.3), 1.5, 1.5, fc=PALETA["ausente"], ec=PALETA["neutro"], lw=1.2))
    ax.text(2.65, 2.05, "∅", ha="center", va="center", fontsize=15, color="#6B6B6B")
    ax.text(2.65, 1.0, "hora 2: ausente", ha="center", va="top", fontsize=7, color=TEXTO)
    ax.text(3.9, 3.7, "Microcaso: dos horas de igual peso", ha="left", va="top", fontsize=9,
            fontweight="bold", color=TEXTO)
    lineas = [
        f"cobertura {fmt(micro['cobertura_pct'], 0)}%",
        f"continuidad observada {fmt(micro['observada_pct'], 0)}%",
        f"límites {fmt(micro['inferior_pct'], 0)} a {fmt(micro['superior_pct'], 0)}%",
        "100% observado no es 100% conocido",
    ]
    for i, t in enumerate(lineas):
        ax.text(3.9, 2.85 - i * 0.62, t, ha="left", va="top", fontsize=8.5, color=TEXTO)


def _pie(fig, y=0.005):
    """entrada: figura de matplotlib
    desc: agrega la nota al pie con la fuente y el aviso de datos simulados
    salida: ninguna, modifica la figura"""
    fig.text(0.01, y, NOTA_FUENTE, fontsize=7.5, color="#6B6B6B", ha="left", va="bottom")


def _contexto(sector=None, dia=None):
    """entrada: sector y día opcionales
    desc: carga el calendario, elige sector-día si no se indican y calcula serie y métricas
    salida: tupla con sector, día, serie del día y métricas"""
    cal = cargar_calendario()
    if sector is None or dia is None:
        s0, d0 = elegir_sector_dia(cal)
        sector = sector or s0
        dia = dia or d0
    df = serie_dia(cal, sector, dia)
    return sector, pd.Timestamp(dia).date(), df, limites_continuidad(df)


def figura_deficiente(sector=None, dia=None):
    """entrada: sector y día opcionales
    desc: construye solo la figura deficiente con la línea que cruza las horas ausentes pintadas como 0
    salida: figura de matplotlib"""
    sector, dia, df, _ = _contexto(sector, dia)
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    dibujar_deficiente(ax, df)
    fig.subplots_adjust(left=0.10, right=0.97, top=0.90, bottom=0.25)
    _pie(fig)
    return fig


def figura_corregida(sector=None, dia=None):
    """entrada: sector y día opcionales
    desc: construye solo la figura corregida con huecos, bandas de ausencia, límites, meta y microcaso
    salida: figura de matplotlib"""
    sector, dia, df, res = _contexto(sector, dia)
    fig = plt.figure(figsize=(9, 6.6))
    gs = GridSpec(2, 1, height_ratios=[4.2, 1.1], hspace=0.55, left=0.09, right=0.80, top=0.82, bottom=0.07)
    dibujar_corregido(fig.add_subplot(gs[0]), df, res, sector, dia)
    dibujar_microcaso(fig.add_subplot(gs[1]), datos_microcaso())
    _pie(fig)
    return fig


def figura_par(sector=None, dia=None):
    """entrada: sector y día opcionales, por defecto el sector-día con más horas ausentes
    desc: construye la figura lado a lado con el deficiente, el corregido y el microcaso
    salida: figura de matplotlib"""
    sector, dia, df, res = _contexto(sector, dia)
    fig = plt.figure(figsize=(17, 7.6))
    gs = GridSpec(2, 2, height_ratios=[4.2, 1.1], width_ratios=[1, 1.1], hspace=0.6, wspace=0.16,
                  left=0.05, right=0.895, top=0.80, bottom=0.07)
    dibujar_deficiente(fig.add_subplot(gs[0, 0]), df)
    dibujar_corregido(fig.add_subplot(gs[0, 1]), df, res, sector, dia)
    ax_t = fig.add_subplot(gs[1, 0])
    ax_t.axis("off")
    media_def = df["continuidad_h"].fillna(0).mean()
    ax_t.text(0, 0.95, "Efecto del error", fontsize=9.5, fontweight="bold", color=PALETA["alerta"], va="top")
    ax_t.text(0, 0.55, f"{res['ausentes'] + res['invalidas']} de {res['horas']} horas sin lectura válida se "
              f"muestran como interrupción total.\nPromedio aparente {fmt(media_def)}%, frente a "
              f"{fmt(res['observada_pct'])}% observado.", fontsize=8.5, color=TEXTO, va="top")
    dibujar_microcaso(fig.add_subplot(gs[1, 1]), datos_microcaso())
    fig.suptitle("Gráfico deficiente y su corrección: la hora ausente no es una interrupción",
                 x=0.05, ha="left", fontsize=14, fontweight="bold", color=TEXTO, y=0.985)
    _pie(fig)
    return fig


def _caja(ax, x, y, w, h, fc="white", ec="#9AA0A6", lw=1.0, ls="-", z=2, hatch=None):
    """entrada: ejes, esquina inferior izquierda, ancho y alto, estilo
    desc: dibuja un rectángulo del boceto en coordenadas de datos
    salida: ninguna, agrega el parche a los ejes"""
    ax.add_patch(plt.Rectangle((x, y), w, h, fc=fc, ec=ec, lw=lw, ls=ls, zorder=z, hatch=hatch))


def _t(ax, x, y, texto, tam=7, color=TEXTO, ha="left", va="center", peso="normal", z=5):
    """entrada: ejes, posición, texto y estilo
    desc: escribe una etiqueta del boceto en coordenadas de datos
    salida: ninguna, agrega el texto a los ejes"""
    ax.text(x, y, texto, fontsize=tam, color=color, ha=ha, va=va, fontweight=peso, zorder=z)


def _boceto_resumen(ax, cx, cy, cw, ch):
    """entrada: ejes y rectángulo de contenido de la pestaña
    desc: dibuja seis fichas de KPI, tres de calidad y el top 3 de sectores
    salida: ninguna, modifica los ejes"""
    for i in range(6):
        x = cx + (i % 3) * 15.5
        y = cy + ch - 8 - (i // 3) * 9.5
        _caja(ax, x, y, 14.5, 8, fc="#F4F4F4")
        _t(ax, x + 1, y + 5.8, f"KPI {i + 1}", 5.8, "#555555")
        _t(ax, x + 1, y + 2.6, "00,0", 8, TEXTO, peso="bold")
        _t(ax, x + 13.5, y + 1.2, "cob. 00%", 4.6, "#6B6B6B", ha="right")
    for i in range(3):
        x = cx + i * 15.5
        _caja(ax, x, cy + 8.5, 14.5, 5.5, fc="white", ls="--")
        _t(ax, x + 1, cy + 11.3, f"Calidad {i + 1}: n de N", 5, "#555555")
    _t(ax, cx, cy + 5.8, "Top 3 para inspección", 6, TEXTO, peso="bold")
    for i in range(3):
        _caja(ax, cx + i * 15.5, cy, 14.5, 4, fc=PALETA["acento"], ec=PALETA["acento"])
        _t(ax, cx + i * 15.5 + 7.25, cy + 2, f"{i + 1}. A-S?? tipo", 5.2, "white", ha="center")


def _boceto_continuidad(ax, cx, cy, cw, ch):
    """entrada: ejes y rectángulo de contenido de la pestaña
    desc: dibuja una línea con banda de límites, meta, horas ausentes y barras de cobertura
    salida: ninguna, modifica los ejes"""
    top = cy + ch
    base = cy + 12
    _caja(ax, cx, base, cw, top - base, fc="white")
    for gx in (cx + 12, cx + 20, cx + 21.5, cx + 33):
        _caja(ax, gx, base, 3 if gx != cx + 12 else 4, top - base, fc=PALETA["ausente"], ec=PALETA["ausente"], z=1)
    _caja(ax, cx, base + 5, cw, 12, fc=PALETA["acento"], ec=PALETA["acento"], lw=0)
    ax.patches[-1].set_alpha(0.15)
    ax.plot([cx, cx + cw], [top - 3, top - 3], color=PALETA["alerta"], lw=1, ls="--", zorder=3)
    xs = np.array([0, 4, 8, 11, 12, 14, 18, 20, 24, 30, 36, 46])
    ys = np.array([16, 15, 16, 14, np.nan, 15, 16, np.nan, 11, 15, 16, 15]) + base
    ax.plot(cx + xs, ys, color=PALETA["acento"], lw=1.4, marker="o", ms=2, zorder=4)
    _t(ax, cx + cw - 0.5, top - 1.6, "meta", 5, PALETA["alerta"], ha="right")
    _t(ax, cx + 13.5, base + 1.8, "∅", 7, "#6B6B6B", ha="center")
    _t(ax, cx + 17, base + 2.6, "banda: límite inferior a superior", 5, PALETA["acento"])
    _t(ax, cx, cy + 10, "Cobertura por semana (%)", 5.6, TEXTO, peso="bold")
    for i in range(10):
        h = 3 + (i * 7 % 5) * 1.0
        _caja(ax, cx + 1 + i * 4.5, cy, 3.4, h, fc=PALETA["neutro"], ec=PALETA["neutro"])
    _t(ax, cx + cw, cy + 7, "umbral", 5, PALETA["alerta"], ha="right")
    ax.plot([cx, cx + cw], [cy + 6.2, cy + 6.2], color=PALETA["alerta"], lw=0.8, ls=":", zorder=3)


def _rampa(v):
    """entrada: valor de 0 a 1
    desc: interpola de un azul muy claro al acento para codificar cantidad con luminancia
    salida: tupla rgb"""
    claro, oscuro = np.array([0.88, 0.93, 0.97]), np.array([0.12, 0.43, 0.70])
    return tuple(claro + (oscuro - claro) * v)


def _boceto_mapa(ax, cx, cy, cw, ch):
    """entrada: ejes y rectángulo de contenido de la pestaña
    desc: dibuja una grilla sector por día con luminancia, celdas ausentes con símbolo y inválidas con cruz
    salida: ninguna, modifica los ejes"""
    rng = np.random.default_rng(7)
    filas, cols = 6, 14
    w, h = (cw - 6) / cols, (ch - 9) / filas
    for r in range(filas):
        for c in range(cols):
            v = rng.random()
            x, y = cx + 6 + c * w, cy + 7 + r * h
            if v < 0.14:
                _caja(ax, x, y, w, h, fc=PALETA["ausente"], ec="white", lw=0.4)
                _t(ax, x + w / 2, y + h / 2, "∅", 5, "#6B6B6B", ha="center")
            elif v < 0.2:
                _caja(ax, x, y, w, h, fc="white", ec=PALETA["alerta"], lw=0.6)
                _t(ax, x + w / 2, y + h / 2, "×", 6, PALETA["alerta"], ha="center")
            else:
                _caja(ax, x, y, w, h, fc=_rampa(v), ec="white", lw=0.4)
    _t(ax, cx, cy + 7 + filas * h / 2, "sector", 5.2, "#555555", ha="left")
    _t(ax, cx + 6, cy + 4.6, "día (UTC)", 5.2, "#555555")
    for i in range(8):
        _caja(ax, cx + 26 + i * 2.5, cy + 0.6, 2.5, 2.2, fc=_rampa(i / 7), ec="none", lw=0)
    _t(ax, cx + 24.5, cy + 1.7, "valor", 5, "#555555", ha="right")
    _t(ax, cx + 6, cy + 1.7, "∅ ausente  × inválida", 5, "#555555")


def _boceto_energia(ax, cx, cy, cw, ch):
    """entrada: ejes y rectángulo de contenido de la pestaña
    desc: dibuja tres paneles pequeños con la misma escala de tiempo, sin doble eje
    salida: ninguna, modifica los ejes"""
    nombres = ["Intensidad kWh/m³", "Costo CLP/m³", "Diferencia %"]
    for i, n in enumerate(nombres):
        y = cy + 2 + (2 - i) * 10.3
        _caja(ax, cx, y, cw, 9, fc="white")
        _t(ax, cx + 1, y + 7.4, n, 5.6, TEXTO, peso="bold")
        xs = np.linspace(2, cw - 2, 14)
        ys = y + 3.2 + 3 * np.sin(xs / (5 + i)) + 0.05 * xs
        ax.plot(cx + xs, ys - 0.2 * xs * (i == 2) * 0.3, color=PALETA["acento"] if i == 1 else PALETA["neutro"], lw=1.2, zorder=4)
    _t(ax, cx, cy, "mismo eje de tiempo y una escala por panel", 5.2, "#555555")


def _boceto_ranking(ax, cx, cy, cw, ch):
    """entrada: ejes y rectángulo de contenido de la pestaña
    desc: dibuja barras horizontales ordenadas con el top 3 en acento y cobertura baja rotulada
    salida: ninguna, modifica los ejes"""
    n = 8
    h = (ch - 2) / n
    for i in range(n):
        y = cy + ch - 2 - (i + 1) * h
        largo = (cw - 22) * (1 - i * 0.09)
        baja = i in (4, 6)
        color = PALETA["acento"] if i < 3 else PALETA["neutro"]
        _t(ax, cx, y + h * 0.5, f"A-S{i + 10:02d}", 5.5, "#555555")
        _caja(ax, cx + 9, y + h * 0.15, largo, h * 0.7, fc=("white" if baja else color), ec=color,
              lw=0.8, hatch=("////" if baja else None))
        if baja:
            _t(ax, cx + 10 + largo, y + h * 0.5, "cobertura baja", 5, PALETA["alerta"])
        elif i < 3:
            _t(ax, cx + 10 + largo, y + h * 0.5, "operación" if i != 1 else "sensor", 5, PALETA["acento"])
    _t(ax, cx + 9, cy - 0.5, "barras desde cero, orden por valor", 5, "#555555")


def _boceto_calidad(ax, cx, cy, cw, ch):
    """entrada: ejes y rectángulo de contenido de la pestaña
    desc: dibuja seis métricas de calidad como numerador de denominador con barra
    salida: ninguna, modifica los ejes"""
    h = ch / 6
    for i in range(6):
        y = cy + ch - (i + 1) * h
        _t(ax, cx, y + h * 0.55, f"Métrica {i + 1}", 5.8, TEXTO, peso="bold")
        _caja(ax, cx + 14, y + h * 0.25, 18, h * 0.5, fc=PALETA["ausente"], ec="none", lw=0)
        _caja(ax, cx + 14, y + h * 0.25, 18 * (0.25 + 0.1 * i % 0.6), h * 0.5,
              fc=PALETA["alerta"] if i in (3, 4) else PALETA["neutro"], ec="none", lw=0)
        _t(ax, cx + 34, y + h * 0.5, "n de N", 5.6, "#555555")


PESTANAS = [
    ("1  Resumen ejecutivo", _boceto_resumen),
    ("2  Continuidad y cobertura", _boceto_continuidad),
    ("3  Mapa de calor", _boceto_mapa),
    ("4  Energía y volúmenes", _boceto_energia),
    ("5  Ranking", _boceto_ranking),
    ("6  Diagnóstico de calidad", _boceto_calidad),
]
FILTROS = [
    ("Período desde (UTC)", "fecha"),
    ("Período hasta (UTC)", "fecha"),
    ("Sectores", "multi"),
    ("Política", "radio"),
    ("Frecuencia", "radio3"),
    ("Umbral de cobertura", "slider"),
    ("Criterio de ranking", "caja"),
]


def figura_boceto():
    """entrada: ninguna
    desc: dibuja el boceto del tablero con la barra de filtros y las seis pestañas en una grilla de 2 por 3
    salida: figura de matplotlib"""
    fig, ax = plt.subplots(figsize=(16, 10))
    ax.set_xlim(0, 200)
    ax.set_ylim(0, 120)
    ax.axis("off")
    _t(ax, 2, 116, "Boceto del tablero · Aguas Andinas · V1", 14, TEXTO, peso="bold")
    _t(ax, 2, 111.5, "Barra lateral común y seis pestañas. Cada pestaña muestra una vista, un botón de descarga y su leyenda de lectura.",
       8, "#555555")
    # barra lateral
    _caja(ax, 2, 4, 36, 103, fc="#F4F4F4", lw=1.2)
    _t(ax, 4, 103, "Filtros", 10, TEXTO, peso="bold")
    y = 97
    for nombre, tipo in FILTROS:
        _t(ax, 4, y, nombre + (" (obligatorio)" if "Período" in nombre else ""), 6.8, TEXTO)
        if tipo == "fecha":
            _caja(ax, 4, y - 6, 32, 4.2, fc="white")
            _t(ax, 5, y - 3.9, "2025-08-01 00:00", 6, "#6B6B6B")
        elif tipo == "multi":
            _caja(ax, 4, y - 8, 32, 6.2, fc="white")
            _t(ax, 5, y - 4.9, "A-S00, A-S01 ... (30)", 6, "#6B6B6B")
        elif tipo == "radio":
            for k, lab in enumerate(["A", "B"]):
                ax.add_patch(plt.Circle((6 + k * 12, y - 4.2), 1.2, fc=PALETA["acento"] if k else "white", ec=TEXTO, lw=0.8, zorder=3))
                _t(ax, 8 + k * 12, y - 4.2, "Política " + lab, 6, TEXTO)
        elif tipo == "radio3":
            for k, lab in enumerate(["total", "mes", "semana"]):
                ax.add_patch(plt.Circle((6 + k * 10.5, y - 4.2), 1.2, fc=PALETA["acento"] if k == 1 else "white", ec=TEXTO, lw=0.8, zorder=3))
                _t(ax, 8 + k * 10.5, y - 4.2, lab, 6, TEXTO)
        elif tipo == "slider":
            ax.plot([5, 35], [y - 4.2, y - 4.2], color=PALETA["neutro"], lw=2, zorder=3)
            ax.add_patch(plt.Circle((28, y - 4.2), 1.5, fc=PALETA["acento"], ec="none", zorder=4))
            _t(ax, 36, y - 7.3, "80 %", 6, "#6B6B6B", ha="right")
        else:
            _caja(ax, 4, y - 6, 32, 4.2, fc="white")
            _t(ax, 5, y - 3.9, "continuidad / combinado  ▾", 6, "#6B6B6B")
        y -= 12.4
    _t(ax, 4, 6.5, "Los filtros aplican a las seis pestañas", 5.6, "#555555")
    # pestañas en grilla 2 x 3
    ancho, alto, sep = 50.5, 49.5, 2.2
    for i, (titulo, dibujar) in enumerate(PESTANAS):
        fila, col = divmod(i, 3)
        x = 42 + col * (ancho + sep)
        y = 58 + (1 - fila) * (-54) if fila else 58
        y = 58 if fila == 0 else 4
        _caja(ax, x, y, ancho, alto, fc="white", ec="#777777", lw=1.2)
        _caja(ax, x, y + alto - 6, ancho, 6, fc="#E9ECEF", ec="#777777", lw=1.2)
        _t(ax, x + 2, y + alto - 3, titulo, 8, TEXTO, peso="bold")
        dibujar(ax, x + 2, y + 9, ancho - 4, alto - 17)
        _caja(ax, x + 2, y + 1.6, 12, 4.4, fc=PALETA["acento"], ec=PALETA["acento"])
        _t(ax, x + 8, y + 3.8, "↓ CSV", 6, "white", ha="center")
        _t(ax, x + 16, y + 3.8, "unidad · período · corte · cobertura", 5.6, "#555555")
    _pie(fig, 0.003)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.03)
    return fig


if __name__ == "__main__":
    RUTA_FIGURAS.mkdir(parents=True, exist_ok=True)
    sector, dia, df, res = _contexto()
    micro = datos_microcaso()
    for nombre, fig in [("byron_grafico_deficiente.png", figura_deficiente(sector, dia)),
                        ("byron_grafico_corregido.png", figura_corregida(sector, dia)),
                        ("byron_par_deficiente_corregido.png", figura_par(sector, dia)),
                        ("byron_boceto_tablero.png", figura_boceto())]:
        fig.savefig(RUTA_FIGURAS / nombre, dpi=150, facecolor="white")
        plt.close(fig)
        print("guardado", RUTA_FIGURAS / nombre)
    print(f"sector {sector}, día {dia} UTC (ago-dic 2025)")
    print(f"horas {res['horas']}: válidas {res['validas']}, ausentes {res['ausentes']}, inválidas {res['invalidas']}")
    print(f"cobertura {res['cobertura_pct']:.2f}% simple, {res['cobertura_ponderada_pct']:.2f}% ponderada")
    print(f"continuidad observada {res['observada_pct']:.2f}%")
    print(f"límites {res['inferior_pct']:.2f}% a {res['superior_pct']:.2f}%")
    print(f"promedio aparente de la versión deficiente {df['continuidad_h'].fillna(0).mean():.2f}%")
    print(f"minutos de interrupción en horas válidas {df.loc[df['estado'].eq(VALIDA), 'minutos_interrupcion'].sum():.0f}")
    print(f"microcaso: cobertura {micro['cobertura_pct']:.0f}%, observada {micro['observada_pct']:.0f}%, "
          f"límites {micro['inferior_pct']:.0f} a {micro['superior_pct']:.0f}%")
