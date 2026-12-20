# Aguas Andinas · Preparación y calidad

Preparación de Bastián Brito e integración de José Marin para la entrega integrada. El caso usa datos simulados de 30 sectores durante 2025. El trabajo de esta carpeta prepara la telemetría y conserva evidencia para comparar las políticas A y B y distinguir evidencia operacional de incertidumbre de medición.

## Regenerar la integración y los seis KPI

Desde esta carpeta, en un entorno Python activo, ejecutar `python -m pip install -r requirements.txt` y luego `python generar_resultados.py`. El proceso verifica las fuentes, ejecuta la limpieza y genera las cuatro tablas, la matriz de 12 reglas, las seis métricas de calidad y la [comparación A/B](salidas/tablas/comparacion_politicas.csv). No hace falta correr primero los comandos de preparación aislada.

Ver [instrucciones para Windows, contrato de tablas y conexión con Streamlit](INTEGRACION.md), [notebook ejecutado](integracion_kpi.ipynb) y [fichas de negocio](salidas/tablas/fichas_kpi.csv). Las máscaras A/B son decisiones de implementación documentadas para revisión del equipo. Los resultados de preparación que siguen describen la etapa **anterior** a R08, R11 y R12.

## Datos de entrada

Los tres lotes, sus metadatos, el diccionario y las plantillas están en [04_Aguas_Andinas_alumnos](../04_Aguas_Andinas_alumnos/). La preparación lee cada CSV como texto para conservar valores de origen. Los complementarios sirven para validar e integrar los hechos. Los CSV originales se conservan intactos.

| Lote | Filas recibidas | Copias adicionales | Corte UTC |
|---|---:|---:|---|
| Base | 130.972 | 652 | 2025-07-08 |
| Actualización | 22.432 | 112 | 2025-08-08 |
| Ampliación | 100.000 | 0 | 2026-01-08 |
| Total | 253.404 | 764 | Según el lote |

Quedan **252.640 filas después de retirar copias exactas**. Su validez para cada cálculo se evalúa por separado.

## Entorno

Se usa Python 3.11 o superior y el [requirements.txt del proyecto](../04_Aguas_Andinas_alumnos/requirements.txt). Para preparar un entorno desde esta carpeta:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r ../04_Aguas_Andinas_alumnos/requirements.txt
```

Desde esta carpeta, validar y regenerar el avance:

```sh
.venv/bin/python -B -m unittest -v pruebas_limpieza
.venv/bin/python -B calidad.py --salida /tmp/aguas-andinas-e2 --incluir-deduplicado
```

El segundo comando genera el resumen, el reporte R01, las copias retiradas, la bitácora, la cuarentena, la matriz de reglas y las métricas disponibles. La opción `--incluir-deduplicado` agrega `telemetria_deduplicada.csv` para inspección manual. El parámetro `--raiz-datos` permite indicar otra ubicación con `metadatos.json` y `datos/`. Las verificaciones se ejecutaron con Python 3.12.14 y pandas 2.3.3. El entorno existente en `../04_Aguas_Andinas_alumnos/.venv` también sirve.

Para conservar tipos de datos, el notebook y el tablero pueden importar los módulos del avance:

```python
from limpieza import ejecutar_limpieza
from calidad import construir_matriz_reglas, resumen_metricas_calidad_preparacion

resultado = ejecutar_limpieza(estricto_hashes=True)
hechos = resultado.deduplicado
matriz = construir_matriz_reglas(resultado)
metricas = resumen_metricas_calidad_preparacion(resultado)
```

`id_trazable` identifica una fila de origen y enlaza con `id_registro` de la bitácora. `fila_origen` cuenta desde 1, justo después del encabezado. Para la grilla, usar `sector_id_enlace` y `fecha_hora_utc_enlace` en filas con `_enlace_calendario_disponible`, resolviendo antes la cardinalidad de las claves conflictivas. Las evaluaciones externas usan el índice de los hechos deduplicados. La elegibilidad por indicador se obtiene con `evaluar_elegibilidad_politicas` una vez acordadas las máscaras.

## Controles de calidad

| Regla | Comprobaciones de preparación |
|---|---|
| R01 | Esquema esperado por lote, archivos ausentes y columnas inesperadas. |
| R02–R03 | Números con punto o coma decimal, fechas UTC, período de negocio y orden entre evento, primera carga y corte del lote. |
| R04–R05 | Copias exactas y conflictos de claves. Las copias adicionales se retiran con evidencia. Se preservan las variantes de un conflicto para su revisión. |
| R06–R07 | Completitud de campos críticos y normalización de categorías según el diccionario. |
| R09–R10 | Conversión de ambos volúmenes a m³ y validación de rangos. |

| Métrica | Numerador | Denominador |
|---|---|---|
| Incompletitud crítica | Celdas críticas ausentes | Celdas críticas esperadas, excluidas las estructuralmente ausentes |
| Duplicación exacta | Copias adicionales | Filas recibidas |
| Invalidez | Filas deduplicadas con una o más reglas fallidas | Filas deduplicadas evaluadas |
| Integridad de cruces | Claves con cero o varias coincidencias válidas | Claves evaluadas para ese cruce |
| Latencia excesiva | Primeras cargas con demora mayor a 2 h | Pares de fechas válidos con demora no negativa y primera carga hasta el corte |
| Cobertura analítica | Unidades elegibles para el KPI | Universo observado o esperado definido para el KPI |

El umbral de latencia de 2 h es docente. La primera carga se compara con la hora de negocio y con el corte del lote que contiene el registro.

Las [seis fichas de calidad](salidas/tablas/fichas_calidad.csv) documentan las poblaciones y las acciones. KRI-01, KRI-02 y KRI-06 mantienen su correspondencia con E1. Las tres métricas incorporadas por la pauta usan KRI-07 a KRI-09.

En los tres lotes, la preparación obtiene 3.726 de 2.273.760 celdas críticas ausentes (0,16 %), 764 de 253.404 copias adicionales (0,30 %), 6.844 de 252.640 filas deduplicadas con algún incumplimiento local (2,71 %) y 33.961 de 251.988 lecturas evaluables con demora mayor a dos horas (13,48 %). La integridad de cruces y la cobertura analítica quedan disponibles para calcular con las poblaciones de integración.

| Evidencia de [E1](../04_Aguas_Andinas_alumnos/E1/diagnostico.md) | Regla y comprobación en E2 | Indicador o vista |
|---|---|---|
| Señales de medición en A-S20 a A-S29 | R09 y R10, prueba de conversiones y marcas de rango. R12 completa la revisión de magnitudes. | Diferencia de volúmenes y diagnóstico de calidad |
| Continuidad bajo la meta docente | R10, rango 0–60. R11 y prueba Hora ausente se incorporan con el calendario. | Continuidad, cobertura y límites |
| Menor confiabilidad en agosto–diciembre | R03 y R06, control de fechas, conciliación y denominadores por lote. | Latencia, invalidez y cobertura |
| Sensibilidad del costo a unidades y tarifa | R09, prueba de litros y m³. R08 completa el control de tarifas vigentes. | Costo energético por m³ |

## Integración con el equipo

- **José:** [integración](integracion.py), [alertas R08, R11 y R12](salidas/tablas/alertas_integracion.csv) y [funciones de KPI](indicadores.py). Revisar con Bastián los criterios de A y B. Las filas observadas que fallen una regla conservan su procedencia para distinguirlas de las horas ausentes.
- **Byron:** reutilizar las métricas de calidad con la misma población, filtro y período del tablero. La cobertura debe declarar si su universo es observado o esperado. Tablero en [app.py](app.py), diseño en [DISENO.md](DISENO.md) y sección del notebook en [tablero_diseno.ipynb](tablero_diseno.ipynb).
- **Sepu:** incorporar la bitácora, la matriz, las pruebas de unidades y reingesta y sus rutas de evidencia en el notebook integrado. La comparación final de A y B usará las funciones de KPI del equipo.

El [reparto del equipo](Reparto_Aguas_Andinas.md) detalla las restantes responsabilidades de la entrega.

## Uso de IA

Codex asistió en la integración, las fichas de negocio, los KPI, la documentación y las pruebas. Se verificaron con microcasos, conciliaciones sobre los tres lotes, reejecución en carpeta nueva y comparación del cálculo filtrado con la tabla mensual y un CSV de control. Esto no sustituye la prueba del tablero del equipo.

Antigravity implementó el borrador de los módulos. Codex contrastó las fórmulas con la pauta, corrigió la trazabilidad de la bitácora y las poblaciones evaluables, y verificó la preparación con casos sintéticos, los tres lotes completos y una segunda ejecución del proceso. Incorporar esta evidencia a la declaración del notebook integrado.
