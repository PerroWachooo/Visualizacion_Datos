# Integración y KPI de 2025

Elaboración: José Marin · Caso docente con datos simulados. La entrega del equipo usa un solo notebook: [integracion_kpi.ipynb](integracion_kpi.ipynb) es la sección ejecutable para incorporar al de Sepu. No representa una evaluación real del servicio.

## Acuerdo confirmado con Bastián (Políticas A y B)

Criterios revisados y confirmados entre José Marin y Bastián Brito conforme a la pauta oficial (`Aguas_Andinas_E2_Entrega_Integrada.docx`):

1. **Política A (conservadora):** se mantienen como críticas todas las reglas `R01–R12` tras retirar las copias exactas (`R04`), incluidas las anomalías de primera carga (`R03`) y de magnitud/balance (`R12`), además de la condición propia de cada KPI.
2. **Política B (por indicador):** se conservan las mediciones operacionales si solo falla la primera carga (`R03`), se mantiene el exceso sobre `capacidad_m3_h` (`R12`) como alerta sin descartar la salida positiva para energía/costo, y se excluye `volumen_salida > volumen_entrada` únicamente del balance de volúmenes (`KPI-02`).
3. **Uso en el tablero:** se adopta **B como vista principal** y **A como contraste** para evaluar la sensibilidad de los KPI y del ranking de inspección.

Para evaluar el efecto, revisar la [comparación A/B](salidas/tablas/comparacion_politicas.csv) y las [filas recuperadas por regla](salidas/tablas/recuperadas_B.csv). En continuidad, B aprovecha 5.886 horas-sector adicionales (251.332 frente a 245.446); la continuidad observada pasa de 98,31 % a 98,29 %. Más cobertura no garantiza menor sesgo.

## Reproducción

Desde esta carpeta, con Python ≥ 3.11 y el paquete original [04_Aguas_Andinas_alumnos](../04_Aguas_Andinas_alumnos/) como carpeta hermana (incluye `metadatos.json`, `datos/` y plantillas):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest -v pruebas_limpieza pruebas_integracion
.\.venv\Scripts\python.exe generar_resultados.py
```

En macOS/Linux, crear con `python3 -m venv .venv` y sustituir el ejecutable por `.venv/bin/python`. Para un entorno ya activado basta `python generar_resultados.py`. La carga verifica SHA-256 canónico LF, filas y columnas antes de transformar. Se sobrescriben salidas, no se anexan lecturas. Se pueden indicar `--raiz-datos RUTA` y `--salida RUTA`. Las fichas son documentación versionada en [salidas/tablas](salidas/tablas/), no datos derivados. [Versiones probadas](salidas/evidencias/versiones_probadas.txt) con Python 3.12.2.

**Tablero:** la aplicación de Byron es [app.py](app.py) (V1 congelada en [app_v1.py](app_v1.py)). El comando conjunto es `python generar_resultados.py --tablero app.py`. Esa opción llama a Streamlit tras regenerar las tablas. La aplicación no forma parte de este módulo. Para cotejar la exportación, seleccionar A-S00, octubre de 2025 UTC, B y comparar con [control_octubre.csv](salidas/evidencias/control_octubre.csv), producido por el notebook.

## Contrato de las cuatro tablas

Los [tipos antes de serializar](salidas/tablas/tipos.csv) se conservan en Parquet. Los CSV van en UTF-8, con coma separadora y punto decimal. Al leer fechas, usar UTC. Las horas son inicios de intervalo. Cortes: base 08-07-2025, actualización 08-08-2025 y ampliación 08-01-2026.

| Tabla | Observación y clave | Alcance |
|---|---|---|
| [telemetria_preparada](salidas/datos/telemetria_preparada.parquet) | Registro deduplicado; clave id_trazable, no medicion_id si hubiera conflicto. Incluye campos originales, archivo, fila, lote, corte, motivos y máscaras. | Tres lotes, incluidas fechas que no se pueden ubicar. |
| [calendario_sector_hora](salidas/datos/calendario_sector_hora.parquet) | Sector y fecha UTC únicos. lecturas cuenta hechos enlazados; estado_{política}_{kpi} distingue válida, inválida y ausente. | 30 × 8.760; para costo enero–julio se marca fuera de alcance. |
| [metas_tidy](salidas/datos/metas_tidy.csv) | sector_id, indicador, mes; meta, unidad y sentido en columnas. | 360 metas sector-mes de continuidad (no sumar ni concatenar con el catálogo anterior). |
| [kpi_por_periodo](salidas/datos/kpi_por_periodo.csv) | sector_id, frecuencia, periodo, politica, id. | Mes, semana UTC iniciada en lunes y total de 2025. Las semanas limítrofes solo incluyen horas de 2025. Costo fuera de alcance antes de agosto. |

El calendario es el lado izquierdo de la unión: conserva conexiones vigentes aun sin medición. Los atributos históricos se asignan si y solo si hay una versión en [desde, hasta); no se elige arbitrariamente un candidato. Se cuentan coincidencias por clave antes de incorporar tarifa o meta. Los conflictos de hora permanecen en los hechos y aportan una hora inválida, nunca un promedio. La [conciliación](salidas/tablas/conciliacion_cruces.csv) verifica filas, claves y sumas disponibles en ambos lados; campo vacío significa que la magnitud todavía no existía. Se controla aparte la recuperación de los hechos enlazables únicos.

## Uso en el tablero y en el análisis

```python
import pandas as pd
from indicadores import calcular_kpi

calendario = pd.read_parquet("salidas/datos/calendario_sector_hora.parquet")
vista = calcular_kpi(calendario, "B", sectores=["A-S00"], periodo="mes",
                     desde="2025-10-01", hasta="2025-11-01")
csv_visible = vista.to_csv(index=False)
```

Los filtros de fecha son [desde, hasta) UTC. Usar `por_sector=False` para agregar sectores y `periodo="total"` para todo el intervalo filtrado. No promediar porcentajes ni razones. Para segmentar por comuna filtrar la grilla por comuna; para modo de operación las ausencias no tienen modo conocido, por lo que no se debe presentar el subconjunto como cobertura anual. Una selección vacía conserva columnas y `vista.attrs["estado"]` informa «Sin datos». Mostrar valores redondeados solo al presentar. [Muestra para desarrollo](salidas/tablas/muestra_calendario.csv).

## Decisiones de cálculo y límites

- **A conservadora.** R04 retira copias y las demás reglas R01–R12 son críticas para el conjunto, incluidas carga anómala y plausibilidad. Las conversiones inequívocas no son fallas. Se exige también elegibilidad del indicador (p. ej., salida positiva). Es una decisión de implementación para comparar con el equipo, no un umbral que haya impuesto el profesor.
- **B por indicador.** Esquema, identificación, sector y hora únicos dentro del período, sin cuarentena; se exigen los campos de cada [ficha](salidas/tablas/fichas_kpi.csv). Una falla de primera carga no descarta por sí sola la medición operacional. Salida superior a entrada excluye el balance sin truncarlo. Superar capacidad es alerta, no prueba de error: B conserva la salida positiva para energía y costo. R12 no establece una causa física.
- **Horas desconocidas.** Los registros no enlazables se conservan fuera del calendario. Una hora inválida y una ausente son distintas, aunque ambas sean desconocidas para el KPI. Cobertura simple = válidas / esperadas. Para continuidad, sea T la suma de 60 × conexiones esperadas, V la correspondiente a horas válidas y D el tiempo disponible en ellas. Continuidad = 100 D/V; cobertura ponderada = 100 V/T; límites = 100 D/T y 100 (D + T − V)/T. Si falta un peso no se inventa: se omiten límites y cobertura ponderada. Sin horas válidas no hay estimación puntual.
- **Metas y cambios desde E1.** Brecha mensual = continuidad − meta (pp); negativo indica estar bajo el mínimo docente. Intensidad y costo usan m³ de **salida**, no entrada. KPI-06 usa presión estrictamente menor a 2,5 bar, antes 3,0; KPI-07 es exposición y no reutiliza el código de la antigua frecuencia de interrupciones (KPI-05). No inferir potabilidad, pérdidas oficiales ni cumplimiento normativo.

## Evidencia para el equipo

- Bastián: [matriz por lote](salidas/tablas/matriz_reglas.csv), [alertas](salidas/tablas/alertas_integracion.csv), [cruces por clave distinta](salidas/tablas/integridad_cruces.csv), [horas por sector y lote](salidas/tablas/cobertura_calendario.csv), [métricas](salidas/tablas/metricas_integradas.csv), [exclusiones por vista](salidas/tablas/exclusiones.csv) y [cuarentena](salidas/tablas/cuarentena.csv). R08 cuenta hechos con sector y fecha interpretables, R11 mide hechos defectuosos por separado de horas ausentes y R12 evalúa atributos vigentes y magnitudes disponibles. Una fila puede fallar varias reglas. El aumento de invalidez frente a la preparación local refleja controles adicionales, no un deterioro de la fuente.
- Sepu: [comparación global](salidas/tablas/comparacion_politicas.csv), [filas recuperadas por motivo](salidas/tablas/recuperadas_B.csv) y [pruebas](salidas/evidencias/resultados_pruebas.csv). Para costo, las filas deduplicadas de base y julio son fuera de alcance, no exclusiones. La diferencia relativa es 100 × (B − A) / A si A no es cero. La exposición no lleva denominador.
- Byron: usar [indicadores.py](indicadores.py) sin duplicar cálculos. Verificar en la aplicación las mismas columnas, filtros y población que en el CSV. Los agregados por período no son aditivos entre frecuencias.

| Diagnóstico E1 | Regla y prueba | Resultado o vista |
|---|---|---|
| H1: señales de medición y balance | R09/R12; unidades y alertas de salida | Diferencia, intensidad y diagnóstico |
| H2: continuidad bajo meta | R08/R10/R11; vigencias y hora ausente | Continuidad, cobertura, límites y brecha mensual |
| H3: menor fiabilidad de ampliación | R03/R06/R11; conciliación de 110.160 horas esperadas | Calidad y mapa horario |
| H4: sensibilidad del costo | R08/R09; tarifa ambigua, unidades y razón de sumas | Energía y costo por salida |

El [mapa curricular de esta sección](salidas/tablas/trazabilidad_integracion.csv) conserva las columnas de la plantilla para integrarlo al mapa del equipo.

**IA:** Codex asistió en código, microcasos, fichas y documentación. Se verificaron integridad, conciliaciones, cálculo numérico, denominadores, relectura y exclusiones. El contraste con la interfaz y las sesiones reales de usuarios corresponden al cierre de equipo.
