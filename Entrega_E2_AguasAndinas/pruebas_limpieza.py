"""Pruebas reproducibles de preparación para el notebook integrado."""

import hashlib
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

import pandas as pd

from calidad import (
    calcular_cobertura_analitica,
    calcular_incompletitud_critica,
    calcular_integridad_cruces,
    calcular_invalidez,
    calcular_latencia_excesiva,
    construir_matriz_reglas,
    resumen_metricas_calidad_preparacion,
)
from limpieza import (
    COLUMNAS_PLANTILLA_BITACORA,
    cargar_lotes_crudos,
    ejecutar_limpieza,
    evaluar_elegibilidad_politicas,
    exportar_evidencia_limpieza,
    resumen_conciliacion_limpieza,
)


ORIGEN = Path(__file__).resolve().parent.parent / "04_Aguas_Andinas_alumnos"


def escribir_caso(destino: Path) -> None:
    """Prepara tres lotes pequeños con el mismo esquema y metadatos del caso."""
    meta = json.loads((ORIGEN / "metadatos.json").read_text(encoding="utf-8"))
    ejemplo = {
        "medicion_id": "litros",
        "fecha": "2025-01-01T00:00:00Z",
        "sector_id": "A-S00",
        "volumen_entrada": "1000",
        "volumen_salida": "800",
        "unidad_volumen": "L",
        "presion_bar": "2,5",
        "energia_kwh": "15.5",
        "minutos_interrupcion": "0",
        "modo_operacion": " NORMAL ",
        "cargado_en": "01/01/2025 02:00:00",
    }
    cubicos = dict(
        ejemplo, medicion_id="cubicos", fecha="2025-01-01T01:00:00Z",
        volumen_entrada="1", volumen_salida="0,8", unidad_volumen="m3",
        cargado_en="01/01/2025 04:00:00",
    )
    conflicto = dict(
        cubicos, medicion_id="conflicto", fecha="2025-01-01T02:00:00Z",
    )
    unidad_desconocida = dict(
        cubicos, medicion_id="unidad", fecha="2025-01-01T03:00:00Z",
        unidad_volumen="unidad?", cargado_en="01/01/2025 02:00:00",
    )
    balance = dict(
        cubicos, medicion_id="balance", fecha="2025-01-01T04:00:00Z",
        volumen_salida="1,1", cargado_en="01/01/2025 04:00:00",
    )
    por_lote = {
        "base": [
            ejemplo, ejemplo, cubicos, conflicto,
            dict(conflicto, volumen_salida="0,7"), unidad_desconocida, balance,
        ],
        "actualizacion": [],
        "ampliacion": [],
    }
    for archivo in meta["files"]:
        ruta = Path(archivo["archivo"])
        salida = destino / ruta
        salida.parent.mkdir(parents=True, exist_ok=True)
        if ruta.name == "telemetria_horaria.csv":
            filas = por_lote[ruta.parent.name]
            columnas = pd.read_csv(ORIGEN / ruta, nrows=0).columns
            # El verificador calcula el SHA-256 con saltos LF, también en Windows.
            pd.DataFrame(filas, columns=columnas).to_csv(salida, index=False, lineterminator="\n")
            archivo["filas"] = len(filas)
            archivo["sha256"] = hashlib.sha256(salida.read_bytes()).hexdigest()
        else:
            shutil.copyfile(ORIGEN / ruta, salida)
    (destino / "metadatos.json").write_text(json.dumps(meta), encoding="utf-8")


class PruebasLimpieza(unittest.TestCase):
    def setUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.raiz = Path(temporal.name)
        escribir_caso(self.raiz)
        self.resultado = ejecutar_limpieza(self.raiz, estricto_hashes=True)

    def test_unidades_y_formatos(self):
        por_id = self.resultado.deduplicado.set_index("medicion_id")
        litros = por_id.loc["litros"]
        cubicos = por_id.loc["cubicos"]
        self.assertAlmostEqual(litros["volumen_entrada_m3"], 1)
        self.assertAlmostEqual(litros["volumen_salida_m3"], 0.8)
        diferencia = (litros["volumen_entrada_m3"] - litros["volumen_salida_m3"])
        self.assertAlmostEqual(100 * diferencia / litros["volumen_entrada_m3"], 20)
        self.assertAlmostEqual(cubicos["volumen_entrada_m3"], 1)
        self.assertAlmostEqual(cubicos["volumen_salida_m3"], 0.8)
        self.assertEqual(litros["presion_bar"], 2.5)
        self.assertEqual(litros["modo_operacion"], "normal")
        self.assertEqual(litros["modo_operacion_raw"], " NORMAL ")
        self.assertEqual(litros["cargado_en"], pd.Timestamp("2025-01-01T02:00:00Z"))
        self.assertTrue(pd.isna(por_id.loc["unidad", "volumen_entrada_m3"]))
        self.assertTrue(por_id.loc["unidad", "_r03_carga_antes_evento"])
        self.assertTrue(por_id.loc["balance", "_alerta_salida_supera_entrada"])
        self.assertFalse(por_id.loc["balance", "_r10_falla_rango"])

    def test_conflictos_y_politicas(self):
        resultado = self.resultado
        self.assertEqual(len(resultado.crudo), 7)
        self.assertEqual(len(resultado.copias_retiradas), 1)
        self.assertEqual(len(resultado.deduplicado), 6)
        self.assertEqual(resultado.cuarentena["medicion_id"].tolist(), ["conflicto"] * 2)
        self.assertEqual(tuple(resultado.bitacora.columns), COLUMNAS_PLANTILLA_BITACORA)
        elegibilidad = evaluar_elegibilidad_politicas(
            resultado.deduplicado,
            resultado.evaluaciones_reglas,
            reglas_criticas_a=["R03", "R09"],
            reglas_por_kpi_b={"presion": ["R07"]},
        )
        self.assertEqual(int(elegibilidad["elegible_A"].sum()), 3)
        self.assertEqual(int(elegibilidad["elegible_B_presion"].sum()), 4)
        self.assertFalse(elegibilidad.loc[elegibilidad["en_cuarentena"], "elegible_B_presion"].any())
        eventos = resultado.bitacora.loc[resultado.bitacora["regla"].eq("R05")]
        self.assertEqual(set(eventos["id_registro"]), set(resultado.cuarentena["id_trazable"]))

    def test_metricas_de_preparacion(self):
        resultado = self.resultado
        metricas = resumen_metricas_calidad_preparacion(resultado).set_index("metrica")
        self.assertEqual(metricas.loc["duplicacion_exacta", "numerador"], 1)
        self.assertEqual(metricas.loc["duplicacion_exacta", "denominador"], 7)
        self.assertEqual(metricas.loc["invalidez", "numerador"], 3)
        latencia = calcular_latencia_excesiva(resultado.deduplicado)
        self.assertEqual(latencia["numerador"], 1)
        self.assertEqual(latencia["denominador"], 5)
        self.assertEqual(latencia["demora_negativa_carga_antes_evento"], 1)
        matriz = construir_matriz_reglas(resultado)
        self.assertNotIn("R12", matriz["regla_id"].tolist())
        plantilla = ORIGEN / "plantilla_reglas_calidad.csv"
        self.assertEqual(matriz.columns.tolist(), pd.read_csv(plantilla, nrows=0).columns.tolist())

    def test_reingesta_y_exportacion(self):
        primera = self.resultado
        segunda = ejecutar_limpieza(self.raiz, estricto_hashes=True)
        pd.testing.assert_frame_equal(primera.deduplicado, segunda.deduplicado)
        pd.testing.assert_frame_equal(primera.copias_retiradas, segunda.copias_retiradas)
        rutas = exportar_evidencia_limpieza(primera, self.raiz / "salidas")
        exportar_evidencia_limpieza(segunda, self.raiz / "salidas")
        self.assertEqual(len(pd.read_csv(rutas["bitacora"])), len(segunda.bitacora))

    def test_esquema_reporta_archivo_ausente_y_columna_extra(self):
        base = self.raiz / "datos/base/telemetria_horaria.csv"
        df = pd.read_csv(base, dtype="string")
        df.assign(campo_extra="texto").to_csv(base, index=False)
        (self.raiz / "datos/actualizacion/telemetria_horaria.csv").unlink()
        _, reporte = cargar_lotes_crudos(self.raiz)
        por_lote = reporte.set_index("lote")
        self.assertEqual(por_lote.loc["base", "columnas_inesperadas"], "campo_extra")
        self.assertTrue(por_lote.loc["actualizacion", "archivo_ausente"])
        self.assertFalse(por_lote.loc["base", "cumple_r01"])


class PruebasDatosDelCurso(unittest.TestCase):
    def test_conciliacion_y_reingesta_completa(self):
        primera = ejecutar_limpieza(estricto_hashes=True)
        conteos = resumen_conciliacion_limpieza(primera)
        self.assertEqual(conteos["filas_recibidas"], 253404)
        self.assertEqual(conteos["copias_exactas_retiradas"], 764)
        self.assertEqual(conteos["filas_deduplicadas"], 252640)
        self.assertEqual(conteos["cargas_antes_del_evento"], 300)
        self.assertEqual(conteos["conflictos_medicion_id_tras_copias"], 0)
        self.assertEqual(conteos["conflictos_sector_hora_validable"], 0)
        segunda = ejecutar_limpieza(estricto_hashes=True)
        pd.testing.assert_frame_equal(
            primera.deduplicado, segunda.deduplicado, atol=1e-12, rtol=1e-12,
        )


class PruebasDenominadores(unittest.TestCase):
    def test_incompletitud_e_invalidez_con_poblaciones_parciales(self):
        df = pd.DataFrame({"volumen": [1.0, None]})
        estructural = {"tarifa": pd.Series([True, False])}
        metrica = calcular_incompletitud_critica(
            df, ["volumen", "tarifa"], nulos_estructurales_por_campo=estructural,
        )
        self.assertEqual((metrica["numerador"], metrica["denominador"]), (2, 3))
        evaluaciones = {"R06": (pd.Series([False, True]), pd.Series([False, True]))}
        invalidez = calcular_invalidez(df, evaluaciones)
        self.assertEqual((invalidez["numerador"], invalidez["denominador"]), (1, 1))

    def test_integridad_y_cobertura(self):
        cruce = calcular_integridad_cruces([0, 1, 2])
        self.assertEqual((cruce["numerador"], cruce["denominador"]), (2, 3))
        self.assertEqual(cruce["cero_coincidencias"], 1)
        self.assertEqual(cruce["multiples_coincidencias"], 1)
        with self.assertRaises(ValueError):
            calcular_integridad_cruces([0, -1, 1.5])
        cobertura = calcular_cobertura_analitica(1, 2, tipo_universo="esperado")
        self.assertEqual(cobertura["valor_pct"], 50)
        vacio = calcular_cobertura_analitica(0, 0, tipo_universo="esperado")
        self.assertEqual(vacio["estado"], "Sin datos")
        self.assertTrue(pd.isna(vacio["valor_pct"]))


if __name__ == "__main__":
    unittest.main()
