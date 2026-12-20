"""Pruebas del tablero V1: filtros vacíos, denominador cero, segmentos pequeños, concordancia y arranque."""
import functools
import io
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import visualizaciones as viz
from indicadores import KPI

RESULTADOS = []
SALIDA = BASE / "salidas" / "evidencias" / "tablero_v1" / "resultados_pruebas_tablero.csv"
COLS_TEL = (["sector_id_enlace", "fecha_hora_utc_enlace", "reglas_fallidas", "latencia_horas",
             "_r03_carga_antes_evento", "_r03_carga_despues_corte"]
            + [f"_r06_nulo_orig_{c}" for c in viz.CAMPOS_CRITICOS])


def registrar(prueba):
    """entrada: método de prueba que puede devolver un texto de detalle
    desc: anota el resultado de la prueba para el CSV de evidencia
    salida: método envuelto"""
    @functools.wraps(prueba)
    def interno(self):
        """entrada: instancia de la prueba
        desc: ejecuta y registra OK o FALLO con el detalle
        salida: ninguna"""
        try:
            detalle = prueba(self)
        except Exception as e:
            RESULTADOS.append((prueba.__name__, "FALLO", str(e)[:300].replace("\n", " ")))
            raise
        RESULTADOS.append((prueba.__name__, "OK", detalle or ""))
    return interno


def calendario_minimo(entrada=1.0, salida=0.8):
    """entrada: volúmenes de entrada y salida de una hora
    desc: arma un calendario de 2 horas con una hora ausente, como en pruebas_integracion
    salida: DataFrame con las columnas que usa calcular_kpi"""
    c = pd.DataFrame({
        "fecha": pd.date_range("2025-10-01 00:00", periods=2, freq="h", tz="UTC"),
        "sector_id": "A-S00", "mes": "2025-10", "lote": "ampliacion", "lecturas": [1, 0],
        "conexiones": 100, "minutos_interrupcion": [0.0, np.nan], "volumen_entrada_m3": [entrada, np.nan],
        "volumen_salida_m3": [salida, np.nan], "presion_bar": [2.5, np.nan], "energia_kwh": [2.0, np.nan],
        "costo_clp": [250.0, np.nan], "meta": 99.5, "nombre_sector": "Sector docente"})
    for k in KPI:
        for p in "AB":
            c[f"elegible_{p}_{k}"] = [True, False]
    return c


def calendario_mapa():
    """entrada: ninguna
    desc: arma 3 días de un sector con un día sin lecturas, un día con solo lecturas inválidas y un cero real
    salida: DataFrame con columnas del mapa"""
    f = pd.date_range("2025-10-01", periods=72, freq="h", tz="UTC")
    c = pd.DataFrame({"fecha": f, "sector_id": "A-S00", "mes": "2025-10", "lote": "ampliacion",
                      "lecturas": 1, "conexiones": 100, "minutos_interrupcion": 0.0, "presion_bar": 3.0})
    dia = c.fecha.dt.day
    c.loc[dia.eq(1), "lecturas"] = 0
    for k in KPI:
        for p in "AB":
            c[f"elegible_{p}_{k}"] = ~dia.isin([1, 2])
    return c


class PruebasTablero(unittest.TestCase):
    """entrada: datos reales del tablero
    desc: agrupa las pruebas de vistas, figuras y arranque
    salida: resultado de unittest"""

    @classmethod
    def setUpClass(cls):
        """entrada: ninguna
        desc: carga una sola vez el calendario y la telemetría reales
        salida: ninguna"""
        cls.cal = viz.cargar_calendario()
        cls.tel = viz.cargar_telemetria(columnas=COLS_TEL)

    @registrar
    def test_1_filtro_vacio(self):
        """entrada: sectores vacíos
        desc: las vistas devuelven columnas estables con estado Sin datos y las figuras se construyen
        salida: detalle de las vistas revisadas"""
        c = self.cal
        k_ok = viz.kpi_vista(c, "B", "mes", ["A-S00"], "2025-10-01", "2025-11-01", True)
        k = viz.kpi_vista(c, "B", "mes", [], None, None, True)
        self.assertEqual(list(k.columns), list(k_ok.columns))
        self.assertTrue(k.empty)
        self.assertEqual(k.attrs["estado"], "Sin datos")
        r_ok, r = viz.ranking(c, "B"), viz.ranking(c, "B", sectores=[])
        self.assertEqual(list(r.columns), list(r_ok.columns))
        self.assertEqual(r.attrs["estado"], "Sin datos")
        m_ok, m = viz.metricas_calidad(c, self.tel, "B"), viz.metricas_calidad(c, self.tel, "B", [])
        self.assertEqual(list(m.columns), list(m_ok.columns))
        self.assertEqual(len(m), 6)
        filtradas = m[m.alcance.eq("filtrado")]
        self.assertTrue(filtradas.valor_pct.isna().all() and filtradas.estado.eq("Sin datos").all())
        self.assertEqual(m.attrs["estado"], "Sin datos")
        d_ok, d = viz.datos_mapa_calor(c, "B", "presion_bar", ["A-S00"], "2025-10-01", "2025-10-03"), \
            viz.datos_mapa_calor(c, "B", "presion_bar", [])
        self.assertEqual(list(d.columns), list(d_ok.columns))
        self.assertEqual(d.attrs["estado"], "Sin datos")
        figuras = [viz.fig_continuidad(k), viz.fig_cobertura(k), viz.fig_energia(k), viz.fig_volumenes(k),
                   viz.fig_ranking(r), viz.fig_calidad(m.iloc[0:0]), viz.mapa_calor(c, "B", "cobertura", []),
                   viz.mapa_calor(c, "B", "cobertura", ["A-S00"], "2025-12-31", "2025-01-01")]
        for f in figuras:
            f.to_dict()
            self.assertTrue(any(a.text.startswith("Sin datos") for a in f.layout.annotations))
        return "kpi_vista, ranking, metricas_calidad, datos_mapa_calor y 8 figuras con filtro vacío"

    @registrar
    def test_2_denominador_cero(self):
        """entrada: calendario mínimo con volumen de entrada igual a 0
        desc: la razón no se calcula y el estado es Sin datos, sin ceros inventados
        salida: detalle de la comprobación"""
        k = viz.kpi_vista(calendario_minimo(entrada=0.0, salida=0.0), "B", "total", None, None, None, False)
        f = k[k.kpi.eq("diferencia")].iloc[0]
        self.assertTrue(np.isnan(f.valor))
        self.assertEqual(f.estado, "Sin datos")
        self.assertEqual(f.denominador, 0)
        ok = viz.kpi_vista(calendario_minimo(), "B", "total", None, None, None, False)
        self.assertEqual(ok[ok.kpi.eq("diferencia")].iloc[0].estado, "OK")
        viz.fig_volumenes(k).to_dict()
        return "diferencia con denominador 0 da NaN y Sin datos"

    @registrar
    def test_3_segmento_pequeno(self):
        """entrada: un sector y un día
        desc: KPI, ranking, mapa y calidad funcionan con 24 horas
        salida: detalle del segmento"""
        k = viz.kpi_vista(self.cal, "B", "total", ["A-S00"], "2025-10-01", "2025-10-02", True)
        self.assertTrue(k.esperadas.eq(24).all() and len(k) == 6)
        r = viz.ranking(self.cal, "B", "percentiles", 80, "2025-10-01", "2025-10-02", ["A-S00"])
        self.assertEqual(len(r), 1)
        d = viz.datos_mapa_calor(self.cal, "B", "minutos_interrupcion", ["A-S00"], "2025-10-01", "2025-10-02")
        self.assertEqual(len(d), 1)
        m = viz.metricas_calidad(self.cal, self.tel, "B", ["A-S00"], "2025-10-01", "2025-10-02")
        self.assertEqual(len(m), 6)
        for f in (viz.fig_continuidad(k), viz.fig_cobertura(k), viz.fig_energia(k), viz.fig_volumenes(k),
                  viz.fig_ranking(r), viz.fig_calidad(m), viz.mapa_calor(self.cal, "B", "presion_bar", datos=d)):
            f.to_dict()
        return "A-S00 el 2025-10-01 con 24 horas esperadas"

    @registrar
    def test_4_concordancia_vista_exportacion(self):
        """entrada: control de octubre para A-S00 en política B
        desc: la tabla visible coincide con la evidencia y el CSV exportado conserva los valores
        salida: detalle de las columnas comparadas"""
        vista = viz.tabla_visible(viz.kpi_vista(self.cal, "B", "mes", ["A-S00"], "2025-10-01", "2025-11-01", True))
        control = pd.read_csv(BASE / "salidas" / "evidencias" / "control_octubre.csv")
        self.assertEqual(len(vista), len(control))
        self.assertEqual(vista.kpi.tolist(), control.kpi.tolist())
        for col in ("numerador", "denominador", "valor"):
            np.testing.assert_allclose(vista[col].astype(float), control[col].astype(float), rtol=1e-9, equal_nan=True)
        vuelta = pd.read_csv(io.BytesIO(viz.a_csv(vista)))
        for col in ("numerador", "denominador", "valor", "cobertura_pct"):
            np.testing.assert_allclose(vuelta[col], vista[col].astype(float), rtol=1e-9, equal_nan=True)
        self.assertEqual(vuelta.kpi.tolist(), vista.kpi.tolist())
        return "numerador, denominador y valor de 6 KPI iguales a control_octubre.csv, y CSV de ida y vuelta"

    @registrar
    def test_5_mapa_distingue_ausente_invalida_y_cero(self):
        """entrada: calendario sintético de 3 días
        desc: un día sin lecturas es ausente, un día con lecturas inválidas es inválida y un cero real es valor
        salida: detalle de los estados"""
        c = calendario_mapa()
        d = viz.datos_mapa_calor(c, "B", "minutos_interrupcion").set_index("periodo")
        self.assertEqual(d.estado_celda.tolist(), ["ausente", "inválida", "con dato"])
        self.assertEqual(d.simbolo.tolist(), ["∅", "×", ""])
        self.assertEqual(d.valor.iloc[2], 0.0)
        self.assertTrue(np.isnan(d.valor.iloc[0]) and np.isnan(d.valor.iloc[1]))
        f = viz.mapa_calor(c, "B", "minutos_interrupcion", datos=d.reset_index())
        textos = [t for tr in f.data if tr.type == "scatter" for t in np.atleast_1d(tr.text)]
        self.assertTrue({"∅", "×"} <= set(textos))
        return "ausente con ∅, inválida con × y cero real con valor 0"

    @registrar
    def test_6_metricas_globales_y_filtradas(self):
        """entrada: filtro completo y filtro de un mes
        desc: el filtro completo reproduce metricas_integradas.csv y el filtrado tiene su propio denominador
        salida: detalle de las cifras"""
        g = pd.read_csv(BASE / "salidas" / "tablas" / "metricas_integradas.csv").drop_duplicates("metrica").set_index("metrica")
        m = viz.metricas_calidad(self.cal, self.tel, "B").set_index("metrica")
        for nombre in ("incompletitud_critica", "duplicacion_exacta", "invalidez", "latencia_excesiva"):
            self.assertEqual((m.loc[nombre, "numerador"], m.loc[nombre, "denominador"]),
                             (g.loc[nombre, "numerador"], g.loc[nombre, "denominador"]), nombre)
        f = viz.metricas_calidad(self.cal, self.tel, "B", ["A-S00"], "2025-10-01", "2025-11-01").set_index("metrica")
        self.assertLess(f.loc["invalidez", "denominador"], m.loc["invalidez", "denominador"])
        self.assertEqual(f.loc["integridad_cruces", "alcance"], "global")
        return "4 métricas filtrables reproducen el global y cobertura analítica filtrada usa las horas esperadas del filtro"

    @registrar
    def test_7_ranking_criterios(self):
        """entrada: ranking con ambos criterios y un umbral alto
        desc: hay 3 posiciones, los sectores bajo el umbral quedan marcados y sin posición
        salida: detalle de los tres primeros"""
        r = viz.ranking(self.cal, "B", "percentiles", 80)
        self.assertEqual(r.posicion.dropna().tolist(), list(range(1, 31)))
        b = viz.ranking(self.cal, "B", "brecha", 80)
        self.assertTrue(b.sort_values("posicion").brecha_pp.is_monotonic_increasing)
        duro = viz.ranking(self.cal, "B", "percentiles", 97)
        self.assertTrue((~duro.elegible_umbral).any() and duro.loc[~duro.elegible_umbral, "posicion"].isna().all())
        self.assertTrue(duro.loc[~duro.elegible_umbral, "tipo_inspeccion"].eq("sensor/medición").all())
        self.assertEqual(viz.ranking(self.cal, "B", "percentiles", None).elegible_umbral.all(), True)
        viz.fig_ranking(duro).to_dict()
        return "top3 percentiles " + ", ".join(r.sector_id.head(3)) + " y brecha " + ", ".join(b.sector_id.head(3))

    @registrar
    def test_8_app_arranque_y_filtro_vacio(self):
        """entrada: app.py con AppTest
        desc: corre sin excepciones y, con sectores vacíos, muestra el aviso Sin datos
        salida: detalle de la ejecución"""
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_file(str(BASE / "app.py"), default_timeout=240).run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        self.assertGreaterEqual(len(at.tabs), 6)
        self.assertGreaterEqual(len(at.metric), 9)
        at.sidebar.multiselect[0].set_value([]).run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        self.assertTrue(any("Sin datos" in i.value for i in at.info))
        at.sidebar.multiselect[0].set_value(["A-S00"]).run()
        self.assertEqual(len(at.exception), 0, [e.value for e in at.exception])
        return "arranque, sectores vacíos y un solo sector sin excepciones"

    def test_9_escribir_resultados(self):
        """entrada: resultados acumulados de las pruebas anteriores
        desc: guarda prueba, resultado y detalle en la carpeta de evidencias
        salida: archivo resultados_pruebas_tablero.csv"""
        SALIDA.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(sorted(RESULTADOS), columns=["prueba", "resultado", "detalle"]).to_csv(
            SALIDA, index=False, lineterminator="\n")
        self.assertTrue(SALIDA.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
