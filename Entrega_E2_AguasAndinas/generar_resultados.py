"""Regenera la entrega de integración desde los tres lotes inmutables."""
import argparse
from pathlib import Path
import subprocess
import sys
import unittest

import pandas as pd

import calidad
import limpieza
from indicadores import calcular_kpi, comparar, KPI
from integracion import integrar
from pruebas_integracion import PruebasIntegracion, verificar_conjunto

BASE = Path(__file__).resolve().parent


def guardar(tabla, ruta):
    tabla.to_csv(ruta, index=False, encoding="utf-8", lineterminator="\n")


def evidencia_reglas(i, tablas):
    r = i.resultado
    h = r.deduplicado
    matriz = calidad.construir_matriz_reglas(r, incluir_columnas_lote_clasificacion=True)
    for regla, poblacion in {
        "R08": "Hechos deduplicados con sector y fecha informados e interpretables",
        "R11": "Hechos deduplicados; ausencias aparte en cobertura_calendario.csv",
        "R12": "Hechos con vigencia única; magnitudes si están disponibles en m³",
    }.items():
        matriz.loc[matriz.regla_id.eq(regla), "denominador"] = poblacion
    matriz.loc[matriz.regla_id.eq("R12"), "tratamiento"] = (
        "Conservar alerta. Excluir de A; en B exigir pesos válidos para continuidad y exposición, "
        "y excluir salida mayor que entrada del balance.")
    guardar(matriz, tablas / "matriz_reglas.csv")
    alertas = []
    for regla in ("R08", "R11", "R12"):
        falla, _ = r.evaluaciones_reglas[regla]
        meta = calidad.DEFINICIONES_REGLAS_E2[regla]
        x = h.loc[falla, ["id_trazable", "lote", "sector_id", "fecha", "n_historial",
                          "n_meta", "n_tarifa", "detalle_" + regla]].copy()
        x = x.rename(columns={"detalle_" + regla: "motivo"})
        alertas.append(x.assign(regla=regla, campo=meta["campo"], severidad=meta["severidad"],
                                accion=meta["tratamiento"]))
    alertas = pd.concat(alertas, ignore_index=True)
    guardar(alertas, tablas / "alertas_integracion.csv")
    eventos = []
    parametros = {
        "R08": ["sector_id", "fecha"],
        "R11": ["sector_id", "fecha"],
        "R12": ["volumen_entrada", "volumen_salida", "unidad_volumen"],
    }
    for regla, campos in parametros.items():
        sub = h.loc[r.evaluaciones_reglas[regla][0]]
        for campo in campos:
            preparado = campo + "_m3" if campo.startswith("volumen") else campo
            valor = sub[preparado] if campo != "unidad_volumen" else sub.unidad_volumen.map({"L":"m3", "m3":"m3"})
            eventos.append(pd.DataFrame(dict(
                id_registro=sub.id_trazable, lote=sub.lote, campo=campo,
                valor_original=sub[campo + "_raw"], valor_preparado=valor,
                regla=regla, motivo=sub["detalle_" + regla], accion="marcar sin imputar",
                fecha_ejecucion=pd.Timestamp.now(tz="UTC").isoformat())))
    guardar(pd.concat([r.bitacora, *eventos], ignore_index=True), tablas / "bitacora.csv")
    exclusiones = []
    for k in KPI:
        for p in "AB":
            fuera = ~h["elegible_" + p + "_" + k]
            sub = h.loc[fuera, ["id_trazable", "lote", "reglas_fallidas", "_en_cuarentena"]].copy()
            motivo = h["motivo_B_" + k].copy()
            if p == "A":
                motivo = h.motivo_exclusion_A.where(h.motivo_exclusion_A.ne(""), motivo)
            if k == "costo":
                motivo = motivo.mask(h.lote.ne("ampliacion"), "fuera de alcance")
                sub = sub.loc[sub.lote.eq("ampliacion")]
            exclusiones.append(sub.assign(kpi=k, politica=p, motivo=motivo.loc[sub.index]))
    guardar(pd.concat(exclusiones), tablas / "exclusiones.csv")
    c = i.calendario
    cobertura = c.groupby(["lote", "sector_id"]).agg(
        esperadas=("fecha", "size"), ausentes=("lecturas", lambda x: x.eq(0).sum()),
        conflictos=("lecturas", lambda x: x.gt(1).sum()), lecturas=("lecturas", "sum"))
    guardar(cobertura.reset_index(), tablas / "cobertura_calendario.csv")
    detalle = pd.DataFrame([calidad.calcular_integridad_cruces(nombre_cruce=k, **v)
                            for k, v in i.cruces.items()])
    guardar(detalle, tablas / "integridad_cruces.csv")


def generar(raiz=None, salida=BASE / "salidas"):
    datos, tablas, evidencias = [Path(salida) / d for d in ("datos", "tablas", "evidencias")]
    for directorio in (datos, tablas, evidencias):
        directorio.mkdir(parents=True, exist_ok=True)
    origen = limpieza.ejecutar_limpieza(raiz, estricto_hashes=True)
    print("Integridad y limpieza:", limpieza.resumen_conciliacion_limpieza(origen), flush=True)
    i = integrar(origen, raiz)
    r, c = i.resultado, i.calendario
    print("Calendario:", c.estado_B_continuidad.value_counts().to_dict(), flush=True)
    globales = pd.concat([calcular_kpi(c, p, por_sector=False) for p in "AB"], ignore_index=True)
    kpis = pd.concat([calcular_kpi(c, p, periodo=f) for p in "AB"
                      for f in ("mes", "semana", "total")], ignore_index=True)
    ab = comparar(globales, r)
    control = verificar_conjunto(i, kpis, ab)
    print("Control del conjunto:", control, flush=True)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(PruebasIntegracion)
    nombres = [t.id() for t in suite]
    resultado = unittest.TextTestRunner(verbosity=1).run(suite)
    if not resultado.wasSuccessful():
        raise RuntimeError("Fallaron los microcasos")
    guardar(pd.DataFrame([dict(prueba=n, estado="OK") for n in nombres] +
                         [dict(prueba="conjunto_completo", **control)]), evidencias / "resultados_pruebas.csv")
    h = r.deduplicado
    h.to_parquet(datos / "telemetria_preparada.parquet", index=False)
    c.to_parquet(datos / "calendario_sector_hora.parquet", index=False)
    guardar(i.metas, datos / "metas_tidy.csv")
    guardar(kpis, datos / "kpi_por_periodo.csv")
    esquema = pd.concat([d.dtypes.astype(str).rename("tipo").rename_axis("columna").reset_index()
                         .assign(tabla=nombre) for nombre, d in [
                             ("telemetria_preparada", h), ("calendario_sector_hora", c),
                             ("metas_tidy", i.metas), ("kpi_por_periodo", kpis)]])
    guardar(esquema, tablas / "tipos.csv")
    guardar(ab, tablas / "comparacion_politicas.csv")
    guardar(i.conciliacion, tablas / "conciliacion_cruces.csv")
    guardar(origen.integridad_archivos, evidencias / "integridad_archivos.csv")
    limpieza.exportar_evidencia_limpieza(r, tablas)
    evidencia_reglas(i, tablas)
    coberturas = [dict(elegibles=f.validas, universo=f.esperadas, tipo_universo="esperado",
                       kpi=f.kpi, politica=f.politica) for f in globales.itertuples()]
    calidad_final = calidad.resumen_metricas_calidad_preparacion(
        r, cruces_validados=i.cruces, coberturas_validadas=coberturas)
    guardar(calidad_final, tablas / "metricas_integradas.csv")
    muestra = c.groupby("estado_B_continuidad", observed=True).head(3)
    guardar(muestra, tablas / "muestra_calendario.csv")
    recuperadas = []
    for k in KPI:
        extra = h["elegible_B_" + k] & ~h["elegible_A_" + k]
        conteos = h.loc[extra].groupby(["lote", "motivo_exclusion_A"]).size()
        recuperadas.append(conteos.rename("filas").reset_index().assign(kpi=k))
    guardar(pd.concat(recuperadas), tablas / "recuperadas_B.csv")
    return ab


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raiz-datos", type=Path)
    parser.add_argument("--salida", type=Path, default=BASE / "salidas")
    parser.add_argument("--tablero", type=Path, help="Aplicación Streamlit del equipo")
    args = parser.parse_args()
    resumen = generar(args.raiz_datos, args.salida)
    print(resumen[["kpi", "valor_A", "valor_B", "unidad"]].to_string(index=False))
    if args.tablero:
        if not args.tablero.is_file():
            parser.error(f"No está la aplicación: {args.tablero}")
        subprocess.run([sys.executable, "-m", "streamlit", "run", str(args.tablero)], check=True)
