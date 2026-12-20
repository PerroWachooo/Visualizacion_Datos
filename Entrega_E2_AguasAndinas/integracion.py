"""Integración horaria del caso docente. Nunca modifica los CSV de origen."""
from dataclasses import dataclass, replace
import numpy as np
import pandas as pd

import limpieza

CLAVE = ["sector_id", "fecha"]
MENSUAL = ["sector_id", "mes"]
SUMAS = ["volumen_entrada_m3", "volumen_salida_m3", "energia_kwh",
         "minutos_interrupcion", "exposicion", "costo_clp"]
CRITICAS_A = ("R01", "R02", "R03", "R05", "R06", "R07", "R08", "R09", "R10", "R11", "R12")


@dataclass
class Integracion:
    resultado: limpieza.ResultadoLimpieza
    calendario: pd.DataFrame
    metas: pd.DataFrame
    conciliacion: pd.DataFrame
    cruces: dict


def leer_dimensiones(raiz):
    carpeta = limpieza.resolver_raiz_datos(raiz) / "datos" / "complementarios"
    historial = pd.read_csv(carpeta / "sectores_historial.csv", dtype="string")
    for col in ("vigente_desde", "vigente_hasta"):
        historial[col] = pd.to_datetime(historial[col], utc=True, errors="raise")
    for col in ("conexiones", "capacidad_m3_h"):
        historial[col] = pd.to_numeric(historial[col], errors="coerce")
    tarifas = pd.read_csv(carpeta / "tarifas_energia.csv", dtype="string")
    tarifas["tarifa_kwh_clp"] = pd.to_numeric(tarifas.tarifa_kwh_clp, errors="coerce")
    tarifas = tarifas[tarifas.mes.between("2025-08", "2025-12")]
    ancho = pd.read_csv(carpeta / "metas_2025_ancho.csv", dtype="string")
    metas = ancho.melt(id_vars=["sector_id", "indicador", "unidad", "sentido"],
                       value_vars=[f"m2025_{i:02d}" for i in range(1, 13)],
                       var_name="mes", value_name="meta")
    metas["mes"] = metas.mes.str[1:].str.replace("_", "-").astype("string")
    metas["meta"] = pd.to_numeric(metas.meta, errors="coerce")
    if not (metas.indicador.eq("continuidad_pct") & metas.unidad.eq("%")
            & metas.sentido.eq("minimo")).fillna(False).all():
        raise ValueError("Revisar indicador, unidad o sentido de metas")
    return historial, tarifas, metas


def unir_historial(base, historial):
    """Cuenta TODAS las vigencias. Si hay ambigüedad no escoge una versión."""
    pares = base[CLAVE].reset_index(drop=True).rename_axis("_fila").reset_index()
    candidatos = pares.merge(historial, on="sector_id", how="inner", validate="m:m")
    vigentes = candidatos.loc[(candidatos.fecha >= candidatos.vigente_desde)
                              & (candidatos.fecha < candidatos.vigente_hasta)]
    conteos = vigentes.groupby("_fila").size()
    unicos = vigentes.loc[~vigentes._fila.duplicated(False)].set_index("_fila")
    atributos = unicos.drop(columns=CLAVE).reindex(pares.index)
    atributos["n_historial"] = conteos.reindex(pares.index, fill_value=0)
    atributos.index = base.index
    return base.join(atributos, validate="1:1")


def unir_mensual(base, tabla, nombre):
    n = "n_" + nombre
    conteo = tabla.groupby(MENSUAL).size().rename(n)
    unicos = tabla.loc[~tabla.duplicated(MENSUAL, keep=False)].set_index(MENSUAL)
    salida = base.join(conteo.to_frame().join(unicos, validate="1:1"),
                       on=MENSUAL, validate="m:1")
    salida[n] = salida[n].fillna(0).astype(int)
    return salida


def conciliar(antes, despues, nombre, clave):
    """El lado izquierdo conserva sus claves y las magnitudes ya disponibles."""
    filas = []
    for etapa, tabla in (("antes", antes), ("despues", despues)):
        fila = dict(cruce=nombre, etapa=etapa, filas=len(tabla),
                    claves=len(tabla[clave].drop_duplicates()))
        for col in SUMAS:
            if col in antes:
                fila[col] = tabla[col].sum(min_count=1)
        filas.append(fila)
    if not antes[clave].reset_index(drop=True).equals(despues[clave].reset_index(drop=True)):
        raise ValueError(f"{nombre}: cambió el orden o la población de claves")
    for col in filas[0].keys() - {"cruce", "etapa"}:
        if pd.isna(filas[0][col]) and pd.isna(filas[1][col]):
            continue
        np.testing.assert_allclose(float(filas[0][col]), float(filas[1][col]),
                                   rtol=1e-10, atol=1e-8, equal_nan=True)
    return filas


def evaluar_reglas(h):
    """R08 sobre claves informadas; R11 sobre hechos; R12 sobre vigencias únicas."""
    evaluable = h.fecha.notna() & h.sector_id.notna()
    aplica = h.mes.between("2025-08", "2025-12").fillna(False)
    h["tarifa_aplica"] = aplica
    h["hora_en_grilla"] = h._enlace_calendario_disponible & h.fecha.dt.year.eq(2025)
    h["conflicto_hora"] = h.hora_en_grilla & h.duplicated(CLAVE, keep=False)
    h["peso_valido"] = (h.conexiones.gt(0) & h.conexiones.mod(1).eq(0)).fillna(False)
    h["tarifa_valida"] = (aplica & h.n_tarifa.eq(1) & h.tarifa_kwh_clp.ge(0)).fillna(False)
    capacidad = h.capacidad_m3_h.gt(0).fillna(False)
    vigente = h.n_historial.eq(1)
    controles = {
        "R08": {
            "historial": evaluable & ~vigente,
            "meta": evaluable & (~h.n_meta.eq(1) | ~h.meta.between(0, 100).fillna(False)),
            "tarifa": evaluable & aplica & ~h.tarifa_valida,
        },
        "R11": {
            "sector": h.sector_id_enlace.isna(),
            "fecha": h.fecha.isna() | h.fecha.ne(h.fecha.dt.floor("h")) | h.fecha.dt.year.ne(2025),
            "conflicto": h.conflicto_hora,
        },
        "R12": {
            "conexiones": vigente & ~h.peso_valido,
            "capacidad": vigente & ~capacidad,
            "entrada_excesiva": capacidad & h.volumen_entrada_m3.gt(h.capacidad_m3_h),
            "salida_excesiva": capacidad & h.volumen_salida_m3.gt(h.capacidad_m3_h),
            "salida_supera_entrada": vigente & h._alerta_salida_supera_entrada,
        },
    }
    poblaciones = {"R08": evaluable, "R11": pd.Series(True, index=h.index), "R12": vigente}
    externas = {}
    for regla, pruebas in controles.items():
        detalle = pd.Series("", index=h.index, dtype="string")
        for motivo, falla in pruebas.items():
            detalle.loc[falla.fillna(False)] += motivo + ";"
        h["detalle_" + regla] = detalle.str.rstrip(";")
        externas[regla] = (detalle.ne(""), poblaciones[regla])
    return externas


def aplicar_politicas(h, reglas):
    base = (h.hora_en_grilla & ~h.conflicto_hora & ~h._r03_fuera_ventana_lote
            & h.medicion_id.notna() & ~h._r01_falla_esquema)
    minutos = h.minutos_interrupcion.between(0, 60) & h.peso_valido
    energia = h.energia_kwh.ge(0) & h.volumen_salida_m3.gt(0)
    mascaras = {
        "continuidad": minutos,
        "diferencia": h.volumen_entrada_m3.ge(0) & h.volumen_salida_m3.ge(0)
                      & ~h._alerta_salida_supera_entrada,
        "intensidad": energia,
        "costo": energia & h.tarifa_valida,
        "presion_baja": h.presion_bar.ge(0),
        "exposicion": minutos,
    }
    elegibilidad = limpieza.evaluar_elegibilidad_politicas(
        h, reglas, reglas_criticas_a=CRITICAS_A,
        mascaras_elegibles_b={k: base & m for k, m in mascaras.items()})
    h["motivo_exclusion_A"] = elegibilidad.motivo_exclusion_A
    for k, mascara in mascaras.items():
        b = elegibilidad["elegible_B_" + k]
        h["elegible_B_" + k] = b
        h["elegible_A_" + k] = b & elegibilidad.elegible_A
        h["motivo_B_" + k] = np.select(
            [h._en_cuarentena, ~base.fillna(False).astype(bool),
             (k == "costo") & ~h.tarifa_aplica, ~mascara.fillna(False).astype(bool)],
            ["cuarentena", "clave, esquema o período", "fuera de alcance", "campos de " + k],
            default="")


def formar_calendario(grilla, h):
    """Un conflicto ocupa una hora inválida, no dos lecturas ni una ausencia."""
    enlazables = h.loc[h.hora_en_grilla]
    conteo = enlazables.groupby(CLAVE).size().rename("lecturas")
    columnas = ["id_trazable", "medicion_id", "modo_operacion", "presion_bar",
                "unidad_volumen", "reglas_fallidas", *SUMAS]
    columnas += [c for c in h if c.startswith("elegible_")]
    unicos = enlazables.loc[~enlazables.conflicto_hora, CLAVE + columnas]
    c = grilla.join(conteo, on=CLAVE, validate="1:1")
    c = c.join(unicos.set_index(CLAVE), on=CLAVE, validate="1:1")
    c["lecturas"] = c.lecturas.fillna(0).astype(int)
    for col in columnas:
        if col.startswith("elegible_"):
            c[col] = c[col].fillna(False)
            estado = np.select([c.lecturas.eq(0), c[col].astype(bool)],
                               ["ausente", "observada válida"], default="observada inválida")
            if col.endswith("_costo"):
                estado = np.where(c.mes.ge("2025-08"), estado, "fuera de alcance")
            c[col.replace("elegible_", "estado_")] = pd.Categorical(estado)
    if c.lecturas.sum() != len(enlazables):
        raise ValueError("Hechos enlazables fuera de la grilla")
    balance = conciliar(grilla, c, "calendario izquierdo", CLAVE)
    recuperados = c.loc[c.id_trazable.notna()].set_index("id_trazable")
    orden = recuperados.reindex(unicos.id_trazable).reset_index()
    balance += conciliar(unicos, orden, "hechos únicos recuperados", ["id_trazable"])
    return c, balance


def integrar(resultado, raiz=None):
    historial, tarifas, metas = leer_dimensiones(raiz)
    horas = pd.date_range("2025-01-01", "2026-01-01", inclusive="left", freq="h", tz="UTC")
    g = pd.MultiIndex.from_product([sorted(resultado.sectores_validos), horas],
                                   names=CLAVE).to_frame(index=False)
    g["sector_id"] = g.sector_id.astype("string")
    if len(g) != 262800 or g.duplicated(CLAVE).any():
        raise ValueError("Se esperan 30 sectores por 8.760 horas UTC")
    g["mes"] = g.fecha.dt.strftime("%Y-%m").astype("string")
    g["lote"] = np.select([g.fecha.dt.month.le(6), g.fecha.dt.month.eq(7)],
                          ["base", "actualizacion"], default="ampliacion")
    g["corte_lote"] = g.lote.map({l: resultado.metadatos["corte_" + l] for l in limpieza.LOTES})
    h = resultado.deduplicado.copy(deep=False)
    h["mes"] = h.mes_utc_enlace
    balance = []
    cruces = {}
    for nombre, tabla in (("historial", historial), ("tarifa", tarifas), ("meta", metas)):
        def cruzar(base):
            if nombre == "historial":
                return unir_historial(base, tabla)
            return unir_mensual(base, tabla, nombre)

        nuevo = cruzar(h)
        balance += conciliar(h, nuevo, nombre, ["id_trazable"])
        h = nuevo
        nueva = cruzar(g)
        balance += conciliar(g, nueva, "grilla_" + nombre, CLAVE)
        g = nueva
        if nombre == "historial":
            h["exposicion"] = h.minutos_interrupcion * h.conexiones
        if nombre == "tarifa":
            h["costo_clp"] = h.energia_kwh * h.tarifa_kwh_clp
        claves = CLAVE if nombre == "historial" else MENSUAL
        evaluadas = h.dropna(subset=claves).drop_duplicates(claves)
        if nombre == "tarifa":
            evaluadas = evaluadas[evaluadas.mes.between("2025-08", "2025-12")]
        cruces[nombre] = {"conteo_coincidencias": evaluadas["n_" + nombre]}
    externas = evaluar_reglas(h)
    reglas = limpieza.integrar_alertas_externas(h, resultado.evaluaciones_reglas, externas)
    h["reglas_fallidas"] = pd.Series("", index=h.index, dtype="string")
    for regla, (falla, _) in sorted(reglas.items()):
        h.loc[falla, "reglas_fallidas"] += regla + ";"
    h["reglas_fallidas"] = h.reglas_fallidas.str.rstrip(";")
    aplicar_politicas(h, reglas)
    c, control = formar_calendario(g, h)
    cuarentena = h.loc[h._en_cuarentena].copy()
    motivos = resultado.cuarentena.set_index("id_trazable").motivos_cuarentena
    cuarentena["motivos_cuarentena"] = cuarentena.id_trazable.map(motivos)
    integrado = replace(resultado, deduplicado=h, evaluaciones_reglas=reglas, cuarentena=cuarentena)
    return Integracion(integrado, c, metas, pd.DataFrame(balance + control), cruces)
