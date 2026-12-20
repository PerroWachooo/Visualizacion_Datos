"""Microcasos y controles sobre las cuatro tablas de la entrega."""
import unittest
import numpy as np
import pandas as pd

from indicadores import calcular_kpi, KPI
from integracion import unir_historial, unir_mensual, CLAVE, MENSUAL


def ejemplo():
    c = pd.DataFrame({
        "fecha": pd.date_range("2025-09-30 23:00", periods=2, freq="h", tz="UTC"),
        "sector_id": "A-S00", "mes": ["2025-09", "2025-10"], "lecturas": [1, 0],
        "conexiones": 100, "minutos_interrupcion": [0, np.nan],
        "volumen_entrada_m3": [1., np.nan], "volumen_salida_m3": [.8, np.nan],
        "presion_bar": [2.5, np.nan], "energia_kwh": [2., np.nan],
        "costo_clp": [250., np.nan], "meta": 99.5,
    })
    for k in KPI:
        c["elegible_B_" + k] = [True, False]
    return c


class PruebasIntegracion(unittest.TestCase):
    def test_hora_ausente(self):
        fila = calcular_kpi(ejemplo()).set_index("kpi").loc["continuidad"]
        self.assertEqual((fila.cobertura_pct, fila.cobertura_ponderada_pct, fila.valor,
                          fila.inferior_pct, fila.superior_pct), (50, 50, 100, 50, 100))

    def test_vigencias(self):
        c = ejemplo()[CLAVE]
        hist = pd.DataFrame({"sector_id": "A-S00", "conexiones": [100, 150],
            "vigente_desde": pd.to_datetime(["2025-01-01", "2025-10-01"], utc=True),
            "vigente_hasta": pd.to_datetime(["2025-10-01", "2026-01-01"], utc=True)})
        r = unir_historial(c, hist)
        self.assertEqual(r.n_historial.tolist(), [1, 1])
        self.assertEqual(r.conexiones.tolist(), [100, 150])
        mal = unir_historial(c, hist.iloc[[0, 0]])
        self.assertEqual(mal.n_historial.tolist(), [2, 0])
        self.assertTrue(mal.conexiones.isna().all())

    def test_denominador_cero(self):
        c = ejemplo()
        c.loc[0, ["volumen_entrada_m3", "volumen_salida_m3"]] = 0
        r = calcular_kpi(c).set_index("kpi").loc["diferencia"]
        self.assertTrue(pd.isna(r.valor))
        self.assertEqual(r.estado, "Sin datos")

    def test_filtro_vacio(self):
        c = ejemplo()
        vacio = calcular_kpi(c, sectores=[])
        self.assertTrue(vacio.empty)
        self.assertEqual(vacio.attrs["estado"], "Sin datos")
        self.assertListEqual(list(vacio), list(calcular_kpi(c)))

    def test_tarifa_ambigua(self):
        c = ejemplo()[MENSUAL]
        tarifas = c.iloc[[0, 0]].assign(tarifa_kwh_clp=[100, 120])
        r = unir_mensual(c, tarifas, "tarifa")
        self.assertEqual(r.n_tarifa.tolist(), [2, 0])
        self.assertTrue(r.tarifa_kwh_clp.isna().all())

    def test_razones_y_umbral(self):
        c = ejemplo()
        c.loc[1] = c.loc[0]
        c.loc[1, ["volumen_salida_m3", "energia_kwh", "presion_bar"]] = [0.2, 1, 2.49]
        r = calcular_kpi(c).set_index("kpi")
        self.assertAlmostEqual(r.loc["intensidad", "valor"], 3)
        self.assertEqual(r.loc["presion_baja", "valor"], 50)
        self.assertEqual(r.loc["exposicion", "valor"], 0)

    def test_costo_fuera_de_alcance(self):
        c = ejemplo()
        c["mes"] = "2025-07"
        c["fecha"] = pd.date_range("2025-07-01", periods=2, freq="h", tz="UTC")
        r = calcular_kpi(c).set_index("kpi").loc["costo"]
        self.assertEqual(r.estado, "Fuera de alcance")
        self.assertTrue(pd.isna(r.valor))
        self.assertEqual(r.esperadas, 0)

    def test_pesos_y_ausencia_total(self):
        c = ejemplo()
        c.loc[1, "conexiones"] = 300
        r = calcular_kpi(c).set_index("kpi")
        self.assertEqual(r.loc["continuidad", "inferior_pct"], 25)
        r = calcular_kpi(c, desde="2025-10-01").set_index("kpi")
        self.assertTrue(r.valor.isna().all())
        self.assertEqual(r.loc["continuidad", "superior_pct"], 100)


def verificar_conjunto(i, kpis, ab):
    h, c = i.resultado.deduplicado, i.calendario
    assert len(h) + len(i.resultado.copias_retiradas) == len(i.resultado.crudo)
    assert h.id_trazable.is_unique and h.id_trazable.notna().all()
    assert len(c) == 262800 and not c.duplicated(CLAVE).any()
    assert c.mes.ge("2025-08").sum() == 110160
    assert c.n_historial.eq(1).all() and c.fecha.ge(c.vigente_desde).all()
    assert c.fecha.lt(c.vigente_hasta).all() and c.conexiones.gt(0).all()
    assert c.loc[c.mes.lt("2025-08"), "tarifa_kwh_clp"].isna().all()
    assert c.loc[c.mes.ge("2025-08"), "n_tarifa"].eq(1).all()
    assert len(i.metas) == 360 and not i.metas.duplicated(MENSUAL + ["indicador"]).any()
    assert c.n_meta.eq(1).all() and c.meta.notna().all()
    assert c.loc[c.mes.lt("2025-08"), "estado_B_costo"].eq("fuera de alcance").all()
    for k in KPI:
        assert not (h["elegible_A_" + k] & ~h["elegible_B_" + k]).any()
    assert not h.loc[h._alerta_salida_supera_entrada, "elegible_B_diferencia"].any()
    assert h.loc[h.elegible_B_intensidad, "volumen_salida_m3"].gt(0).all()
    assert h.loc[h.elegible_B_costo, "tarifa_valida"].all()
    assert not h.loc[h._r10_minutos_fuera_rango, "elegible_B_continuidad"].any()
    assert not kpis.duplicated(["sector_id", "frecuencia", "periodo", "politica", "id"]).any()
    assert (kpis.validas + kpis.ausentes + kpis.invalidas).eq(kpis.esperadas).all()
    assert (ab.delta_validas >= 0).all() and len(ab) == 6
    for p in "AB":
        for k in KPI:
            m = f"elegible_{p}_{k}"
            assert h[m].sum() == c[m].sum()
            assert not c.loc[c.lecturas.ne(1), m].any()
            assert not h.loc[h._en_cuarentena, m].any()
            mensual = kpis.loc[(kpis.politica == p) & (kpis.kpi == k) & (kpis.frecuencia == "mes")]
            fila = ab.set_index("kpi").loc[k]
            for campo in ["numerador", "denominador", "validas"]:
                np.testing.assert_allclose(mensual[campo].sum(min_count=1), fila[campo + "_" + p],
                                           rtol=1e-10, atol=1e-8, equal_nan=True)
    return {"horas": len(c), "hechos": len(h), "ausentes": int(c.lecturas.eq(0).sum()),
            "sin_enlace": int((~h.hora_en_grilla).sum()), "estado": "OK"}
