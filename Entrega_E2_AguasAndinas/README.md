# Aguas Andinas · Entrega integrada de preparación y dashboard (Equipo 04)

**Visualización de Datos 2026 S2 · Profesor Viktor Tapia**
**Integrantes:** Bastián Brito, Byron Caices, José Marin y Benjamín Sepúlveda.

> **Aviso de caso simulado:** Todos los datos, instalaciones, tarifas y metas (`99,5 %` de continuidad, `< 2,5 bar` de presión baja y `2 h` de latencia) son **100 % sintéticos y docentes**. No describen resultados reales de Aguas Andinas ni permiten inferir potabilidad, pérdidas oficiales o cumplimiento sanitario/regulatorio.

**Problema que orienta el análisis:** priorizar **tres sectores para inspección** considerando continuidad, diferencia de volúmenes (`entrada − salida`), energía y confiabilidad de medición, separando la evidencia operacional de la incertidumbre de los sensores. El mismo motor de cálculo (`indicadores.calcular_kpi`) alimenta el notebook, los gráficos y la exportación CSV del tablero.

---

## 1. Reproducción rápida desde una carpeta nueva

Requisitos: **Python ≥ 3.11** (probado en Python 3.12).

### Ubicación y verificación de los datos originales

El pipeline lee sin modificar los 8 archivos originales (`datos/base/`, `datos/actualizacion/`, `datos/ampliacion/`, `datos/dimensiones/`, `datos/complementarios/`) y comprueba su integridad SHA-256 (normalizando saltos LF), conteo de filas y columnas contra `metadatos.json` antes de transformar:

- Si el paquete se descomprime con datos incluidos (`--incluir-datos`) o junto a la carpeta del curso `04_Aguas_Andinas_alumnos/`, la ruta se detecta automáticamente (`./04_Aguas_Andinas_alumnos` o `../04_Aguas_Andinas_alumnos`).
- Si los datos originales están en otra ruta del computador, indicar `--raiz-datos /ruta/a/04_Aguas_Andinas_alumnos`.

| Lote | Período UTC | Corte UTC | Filas recibidas | Copias exactas (`R04`) | Filas deduplicadas |
|---|---|---|---:|---:|---:|
| `base` | Ene–jun 2025 | `2025-07-08` | 130.972 | 652 | 130.320 |
| `actualizacion` | Jul 2025 | `2025-08-08` | 22.432 | 112 | 22.320 |
| `ampliacion` | Ago–dic 2025 | `2026-01-08` | 100.000 | 0 | 100.000 |
| **Total** | **Año 2025** | **Por lote** | **253.404** | **764** | **252.640** |

### Comando probado para regenerar resultados y abrir el tablero

**macOS / Linux:**
```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest -v pruebas_limpieza pruebas_integracion pruebas_tablero
.venv/bin/python generar_resultados.py --tablero app.py
```

**Windows (PowerShell):**
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest -v pruebas_limpieza pruebas_integracion pruebas_tablero
.\.venv\Scripts\python.exe generar_resultados.py --tablero app.py
```

*(Si los datos originales viven fuera de la carpeta descomprimida, añadir `--raiz-datos RUTA_PAQUETE_CURSO` a `generar_resultados.py`).*

### Cómo abrir las dos versiones del tablero (V1 y V2)

- **V1 congelada (usada en la primera ronda con usuarios):**
  ```sh
  streamlit run app_v1.py
  ```
  Importa `visualizaciones_v1.py` para garantizar que ningún cambio posterior altere lo evaluado en la ronda inicial. Capturas en `salidas/evidencias/tablero_v1/`.
- **Versión vigente / V2 (con mejoras tras pruebas de usuarios):**
  ```sh
  streamlit run app.py
  ```
  Los cambios entre V1 y V2 se documentan en [DISENO.md](DISENO.md).

### Cómo comprobar la concordancia entre notebook, tablero y exportación

1. Ejecutar `python generar_resultados.py` (o correr el notebook), lo que verifica integridad y genera `salidas/evidencias/control_octubre.csv` para `A-S00`, período `2025-10-01` a `2025-11-01` UTC, **Política B**, frecuencia `mes`.
2. Abrir el tablero (`streamlit run app.py`), aplicar ese mismo filtro en la barra lateral (`A-S00`, octubre 2025 UTC, Política B, frecuencia `mes`) y pulsar **Descargar CSV de esta tabla**.
3. Comparar el CSV descargado con `salidas/evidencias/control_octubre.csv` (comprobado automáticamente en `pruebas_tablero.py::test_4_concordancia_vista_exportacion`).

---

## 2. Estructura de archivos y productos de la entrega

### Código de preparación, integración, tablero y pruebas

| Archivo | Rol |
|---|---|
| `limpieza.py` | Verificación SHA-256 (`R01`), tipado numérico/fechas UTC (`R02–R03`), deduplicación exacta (`R04`), cuarentena de conflictos (`R05`), completitud/dominios/unidades/rangos (`R06, R07, R09, R10`) y bitácora. |
| `calidad.py` | Matriz de reglas (`plantilla_reglas_calidad.csv`) y las seis métricas operacionales de calidad con etapa y denominador explícitos. |
| `integracion.py` | Cruces validados con `sectores_historial` (`[vigente_desde, vigente_hasta)`), `tarifas_energia` (ago–dic, N:1), `melt` de `metas_2025_ancho`, grilla de `262.800` sector-horas y reglas `R08, R11, R12`. |
| `indicadores.py` | Función única `calcular_kpi` y `comparar` para los seis KPI bajo Políticas A y B. |
| `generar_resultados.py` | Orquestador reproducible: regenera tablas preparadas, evidencias, controles y lanza opcionalmente el tablero. |
| `visualizaciones.py` / `app.py` | Funciones gráficas y tablero Streamlit vigente (V2); V1 congelada en `visualizaciones_v1.py` y `app_v1.py`. |
| `grafico_deficiente.py` | Par docente de gráfico intencionalmente deficiente y su corrección con horas ausentes y límites `0/60`. |
| `pruebas_limpieza.py`, `pruebas_integracion.py`, `pruebas_tablero.py` | 25 pruebas automatizadas (microcasos de las 6 pruebas mínimas ejecutables + controles sobre el conjunto completo). |
| `empaquetar_e2.py` | Auditoría de checklist (`✅/🟡/❌`), unión de fichas (`--unir-fichas`), registro de `pip freeze` (`--versiones`) y armado de `Integrada_Aguas_Andinas_Equipo04.zip` (`--empaquetar`). |

### Tablas preparadas (`salidas/datos/`) y cuarentena (`salidas/tablas/`)

| Salida | Granularidad y clave | Descripción |
|---|---|---|
| `salidas/datos/telemetria_preparada.parquet` | 1 fila por hecho deduplicado (`252.640`); clave `id_trazable` | Conserva valores `*_raw`, `lote`, `corte_lote`, `archivo_origen`, `fila_origen`, volúmenes en `m³`, reglas fallidas y máscaras `elegible_{A,B}_{kpi}`. |
| `salidas/datos/calendario_sector_hora.parquet` | 1 fila por `sector_id × fecha` UTC (`30 × 8.760 = 262.800`) | Grilla anual completa con conexiones vigentes, tarifas ago–dic y estado por KPI (`observada válida`, `observada inválida`, `ausente`). |
| `salidas/datos/metas_tidy.csv` | `sector_id, indicador, mes` (`360` filas) | `metas_2025_ancho.csv` en formato largo (`continuidad_pct = 99,5 %`, sentido `minimo`). Sustituye a `metas_ancho.csv`. |
| `salidas/datos/kpi_por_periodo.csv` | `sector_id, frecuencia, periodo, politica, id` | Los seis KPI por mes, semana UTC (lunes) y total anual bajo Políticas A y B, con numerador, denominador y cobertura. |
| `salidas/tablas/cuarentena.csv` | Registro en conflicto `R05` (`id_trazable`) | Conserva todas las variantes de claves conflictivas sin elegir la primera fila (`0` conflictos en los lotes 2025 tras retirar las `764` copias `R04`; probado con conflictos sintéticos en `pruebas_limpieza.py`). |

### Evidencias, fichas, notebooks y documentos

- **Reglas, bitácora y políticas:** `salidas/tablas/matriz_reglas.csv` (12 reglas por lote y total), `salidas/tablas/bitacora.csv`, `salidas/tablas/copias_retiradas_r04.csv`, `salidas/tablas/comparacion_politicas.csv`, `salidas/tablas/recuperadas_B.csv`, `salidas/tablas/exclusiones.csv`, `salidas/tablas/conciliacion_cruces.csv`, `salidas/tablas/integridad_cruces.csv` y `salidas/tablas/metricas_integradas.csv`.
- **Fichas y trazabilidad:** `salidas/tablas/fichas_kpi.csv` (6 KPI), `salidas/tablas/fichas_calidad.csv` (6 KRI), `salidas/tablas/fichas_indicadores.csv` (unificadas con `python empaquetar_e2.py --unir-fichas`) y `trazabilidad_curso.csv`.
- **Notebooks y síntesis:** notebook único integrado `analisis_integrado.ipynb` (ensamblado desde las secciones ejecutadas `limpieza_calidad.ipynb`, `integracion_kpi.ipynb` y `tablero_diseno.ipynb`), anexo de diseño [DISENO.md](DISENO.md), contrato técnico [INTEGRACION.md](INTEGRACION.md) y `sintesis_ejecutiva.pdf` (máximo 3 páginas).

---

## 3. Políticas A y B y seis métricas de calidad

- **Política A (conservadora):** retira copias exactas (`R04`) y excluye de todos los KPI cualquier fila que incumpla alguna regla `R01–R12` (incluidas anomalías de primera carga `R03` y alertas de capacidad/balance `R12`).
- **Política B (por indicador, vista principal del tablero):** exige esquema, identificación y `sector_id + fecha` únicos sin cuarentena, evaluando únicamente los campos y cruces requeridos por cada KPI. Conserva mediciones operacionales si solo falla la primera carga (`R03`), mantiene el exceso sobre `capacidad_m3_h` (`R12`) como alerta y excluye `volumen_salida > volumen_entrada` solo del balance (`KPI-02`).

| Métrica | Etapa | Numerador / Denominador (2025) | Resultado |
|---|---|---:|---:|
| Incompletitud crítica (`KRI-07`) | Deduplicado en origen | `3.726 / 2.273.760` celdas críticas | `0,16 %` |
| Duplicación exacta (`KRI-02`) | Recepción cruda (`R04`) | `764 / 253.404` filas recibidas | `0,30 %` |
| Invalidez (`KRI-08`) | Deduplicado (12 reglas; local 8 reglas: `6.844`) | `7.194 / 252.640` filas deduplicadas | `2,85 %` |
| Integridad de cruces (`KRI-09`) | Integración validada (historial / tarifa / meta) | `589 / 252.271` (`0 %` en sectores `A-S00..A-S29`) | `0,23 %` |
| Latencia excesiva > 2 h (`KRI-06`) | Pares válidos con demora ≥ 0 (`300` previas aparte) | `33.961 / 251.988` lecturas evaluables | `13,48 %` |
| Cobertura analítica (`KRI-01`) | Calendario esperado (`262.800` h; costo `110.160` h) | Continuidad: `245.446` (A) vs. `251.332` (B) | `93,40 %` (A) / `95,64 %` (B) |

---

## 4. Referencias del método y declaración de uso de IA

- **Referencias:** Wickham, H. (2014), *Tidy Data*, Journal of Statistical Software 59(10); Munzner, T. (2014), *Visualization Analysis and Design*, CRC Press; documentación oficial de `pandas` (`merge(..., validate=...)`, `melt`, `groupby`).
- **Declaración y verificación de IA:** El equipo utilizó asistentes de IA (Claude Code, OpenAI Codex y Google Antigravity) como apoyo en modularización, documentación y baterías de pruebas. Cada resultado fue verificado mediante: (1) validación estricta de hashes SHA-256 sobre los 8 archivos originales, (2) conciliación exacta de filas, claves y sumas antes y después de cada unión, (3) 25 pruebas unitarias automatizadas con microcasos sintéticos y controles sobre el conjunto completo, (4) contraste exacto entre cálculo en notebook, vista del tablero y CSV exportado (`control_octubre.csv`), y (5) sesiones reales con participantes externos documentadas en la bitácora de usuarios.
