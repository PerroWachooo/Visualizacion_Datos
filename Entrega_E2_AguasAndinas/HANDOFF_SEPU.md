# Handoff de Byron a Sepu · tablero V1 listo

Sepu, ya puedes seguir sin esperarme. El tablero V1 está congelado, las funciones para tus cuatro análisis están en `visualizaciones.py` y abajo va una propuesta de protocolo de usuarios con las respuestas correctas ya calculadas. Lo único que necesito de vuelta son las dificultades que observes en las sesiones, para implementar la V2.

## 1. Traer los cambios y abrir el tablero

```sh
git pull                                   # en la raíz del repo
cd Entrega_E2_AguasAndinas
source ../04_Aguas_Andinas_alumnos/.venv/bin/activate   # o tu propio venv con requirements.txt
streamlit run app_v1.py                     # V1 congelada, la que se usa en las pruebas con usuarios
streamlit run app.py                        # versión vigente, que será la V2
```

Si las tablas de `salidas/datos/` no existen o cambiaron las reglas: `python generar_resultados.py --tablero app.py` regenera todo y abre el tablero. El tema claro está fijado en `.streamlit/config.toml`, así que se ve igual en todos los computadores.

**V1 de verdad congelada:** `app_v1.py` importa `visualizaciones_v1.py`, no `visualizaciones.py`. Lo que yo cambie para la V2 no altera la V1 mientras estés haciendo sesiones. No edites ninguno de los dos archivos `_v1`.

## 2. Qué tiene el tablero

Filtros en la barra lateral, comunes a todas las pestañas: período UTC (desde y hasta, inclusive), sectores, política A/B (B por defecto), frecuencia (mes, semana, total), umbral de cobertura (80 % por defecto) y criterio de ranking (percentiles o brecha).

| Pestaña | Qué muestra | Sirve para |
|---|---|---|
| Resumen ejecutivo | 6 KPI con cobertura, 3 métricas de calidad (cobertura, invalidez, latencia) y top 3 | Tarea T1 y la síntesis |
| Continuidad y cobertura | Línea con banda de límites (0 y 60 min en horas desconocidas, ponderado por conexiones) y meta 99,5, barras de cobertura por sector | Análisis 1, tarea T2 |
| Mapa de calor | Sector por hora, día o semana. Ausente con ∅ en gris, inválida con ×, cero real como valor | Análisis 3 |
| Energía y volúmenes | Intensidad y costo en pequeños múltiplos, diferencia de volúmenes | Análisis 2 |
| Ranking | Barras del puntaje, top 3 destacado, tipo de inspección (operación o sensor/medición) | Análisis 4, tareas T1 y T3 |
| Diagnóstico de calidad | Las 6 métricas con numerador de denominador, filtradas por sector y período (integridad de cruces es global) | Tarea T3 |

Cada pestaña tiene un botón **Descargar CSV de esta tabla**, que exporta exactamente lo que se ve. Capturas de las seis vistas en `salidas/evidencias/tablero_v1/`.

## 3. Funciones para tus análisis

Todo sale de `indicadores.calcular_kpi` de José, así que tus cifras y las del tablero siempre cuadran. En tu notebook:

```python
import visualizaciones as viz
cal = viz.cargar_calendario()                       # 262.800 sector-horas de 2025
tel = viz.cargar_telemetria()                       # 252.640 hechos deduplicados
```

- **Análisis 1 (continuidad y cobertura por sector y semana):** `viz.kpi_vista(cal, "B", "semana", sectores, desde, hasta, por_sector=True)` y filtrar `kpi == "continuidad"`. Trae `valor`, `cobertura_pct`, `cobertura_ponderada_pct`, `inferior_pct`, `superior_pct` (límites con 60 y 0 minutos en las horas desconocidas, ponderados por conexiones). Figura: `viz.fig_continuidad(df)`.
- **Análisis 2 (costo por m³):** `viz.kpi_vista(...)` con `kpi in ("intensidad", "costo")`. Costo es razón de sumas (D-09 de la E1). La identidad costo/m³ = (kWh/m³) × (CLP/kWh) y el promedio de razones los calculas tú desde `cal` (columnas `energia_kwh`, `tarifa_kwh_clp`, `volumen_salida_m3`, `costo_clp`, solo ago a dic).
- **Análisis 3 (presión e interrupciones con horas ausentes visibles):** `viz.datos_mapa_calor(cal, "B", "presion_bar" | "minutos_interrupcion" | "cobertura", sectores, desde, hasta, grano="hora")` devuelve una fila por celda con `estado_celda` (con dato, ausente, inválida) y conteos de horas. Figura: `viz.mapa_calor(..., datos=df)`. **Usa grano hora en ventanas de un mes:** con grano día ninguna celda queda totalmente ausente (el máximo es 14 de 24 horas), así que las ausencias no se ven. Ejemplo: A-S26 a A-S29 en diciembre tienen 1.084 horas ausentes de 2.976.
- **Análisis 4 (tres sectores, dos criterios, A y B, con y sin umbral):** `viz.ranking(cal, politica, criterio, umbral_cobertura, desde, hasta)` con `criterio` = `"percentiles"` (D-02 de la E1: promedio de percentiles de peor continuidad, diferencia e intensidad) o `"brecha"` (pp bajo la meta de continuidad), y `umbral_cobertura=None` para quitar el umbral. Los 16 escenarios ya calculados están en `salidas/tablas/ranking_escenarios.csv`.

**Lo que muestran los 16 escenarios (para que partas con hipótesis):**
- A-S20 está en el top 3 en los 16 escenarios, A-S23 en 14 y A-S25 en 10. A-S10 no aparece en ninguno.
- Lo que más mueve el ranking es el criterio. Con percentiles el trío es A-S20, A-S25 y A-S23. Con brecha, A-S25 sale y entra A-S24 (ago a dic) o A-S22 (A, año completo). Sin umbral en ago a dic, A-S28 entra con percentiles porque su cobertura es 75,9 %. Ese es el argumento para justificar el umbral de 80 %.
- En la E1 elegimos A-S20, A-S25 y **A-S10**. En E2, A-S10 queda **cuarto** con percentiles en ago a dic (puntaje 76,9 frente a 79,5 de A-S23). Hay que explicar ese cambio: la intensidad ahora usa m³ de **salida** y la presión baja usa 2,5 bar en vez de 3,0 (ver INTEGRACION.md, sección Decisiones de cálculo).
- Tipo de inspección: es sensor/medición si la cobertura queda bajo el umbral o 5 pp bajo la mediana de los sectores, o si la invalidez supera 2 veces la mediana. Con B quedan marcados A-S26 a A-S29 y con A, A-S20 a A-S29, lo que coincide con la señal de medición H1 de la E1. La regla es relativa porque un 1 % fijo no discriminaba (con A todos lo superan y con B ninguno). Si prefieres otro criterio, `umbral_invalidez=` acepta un valor absoluto.
- La diferencia de volúmenes es de alrededor de 20 % en A-S20 a A-S29, frente a cerca de 13,8 % en el resto (pestaña Energía y volúmenes). Sirve para el hallazgo de operación frente a medición.

## 4. Propuesta de protocolo de usuarios (tú decides)

En `salidas/tablas/protocolo_tareas_usuarios.csv` van tres tareas con su enunciado, el filtro requerido, la respuesta de referencia calculada con el tablero y un criterio de acierto. Son una propuesta: cámbialas si quieres, pero recalcula la respuesta si cambias el enunciado.

| Tarea | Pregunta | Respuesta de referencia | Filtro requerido |
|---|---|---|---|
| T1 priorizar | ¿Qué sector inspeccionar primero en ago a dic 2025 y de qué tipo? | A-S20, operación | Período ago a dic, B, 80 %, percentiles |
| T2 comparar períodos | Continuidad de A-S20 en julio frente a octubre 2025 | Bajó de 98,43 % a 96,84 % (1,6 pp). En octubre la cobertura es 92,3 % y el rango va de 89,4 % a 97,1 % | Sector A-S20, frecuencia mes |
| T3 alerta de calidad | ¿Por qué A-S28 aparece como sensor/medición en ago a dic? | Cobertura 75,9 % (2.787 de 3.672 h), bajo el umbral de 80 %. Además latencia 21,0 % e invalidez 8,7 % | Sector A-S28, período ago a dic |

Registro: usar las columnas exactas de `../04_Aguas_Andinas_alumnos/plantilla_pruebas_usuarios.csv` (participante_anonimo, version, orden_version, tarea_id, respuesta_referencia, respuesta_observada, acierto_0_1, tiempo_segundos, filtro_requerido_0_1, filtro_usado_0_1, observacion). Códigos P01 a P05. Para alternar el orden, los participantes impares hacen V1 y luego V2, y los pares V2 y luego V1. Si la V2 no está lista cuando empieces, haz la primera ronda solo con V1, que es la que me sirve para saber qué mejorar. **No inventar participantes ni tiempos.**

## 5. Lo que necesito de vuelta

Después de la primera ronda con V1, una lista corta con este formato: tarea, qué le costó al participante (cita o descripción), cuántos de N tuvieron el problema y en qué pestaña. Con eso implemento la V2 en `app.py`, la documento en `DISENO.md` (sección Cambios V1 a V2) y te aviso para la segunda ronda.

Mis observaciones de diseñador (**no son resultados de usuarios**, solo candidatas para contrastar con lo que veas):
- El selector de sectores ocupa mucho alto con los 30 elegidos.
- En Energía y volúmenes, el CSV descargable trae solo la tabla de diferencia de volúmenes y no la de intensidad y costo.
- En Diagnóstico, el eje llega a 120 % aunque las tasas son de 0 a 100.
- El tipo de inspección solo aparece como texto al lado de la barra del ranking.

## 6. Para integrar en el notebook único

- Mi sección ejecutada es `tablero_diseno.ipynb`: matriz de Munzner, par deficiente y corregido con su interpretación, 9 pruebas del tablero, concordancia vista-exportación (6 de 6 KPI iguales al control de octubre de José), escenarios de ranking y horas ausentes por grano. Se puede copiar celda por celda o ejecutar tal cual desde esta carpeta.
- Anexo de diseño: `DISENO.md`, con boceto `salidas/figuras/byron_boceto_tablero.png` y par `salidas/figuras/byron_par_deficiente_corregido.png`.
- Prueba técnica de Byron del reparto (Filtro vacío): `pruebas_tablero.py`, test 1 y test 8. Resultado en `salidas/evidencias/tablero_v1/resultados_pruebas_tablero.csv`.
- Para el chequeo de "un KPI en notebook, tablero y exportación": A-S00, octubre 2025, B. El CSV exportado está en `salidas/evidencias/tablero_v1/export_A-S00_2025-10_B.csv` y coincide con `salidas/evidencias/control_octubre.csv`.

## 7. Decisiones abiertas

- **Política principal:** el tablero usa B por defecto y A como contraste, que es la propuesta de José. Bastián todavía no la confirma (INTEGRACION.md, Revisión pendiente). Cambiarla es un solo parámetro.
- **Preguntas de Munzner:** las tres preguntas las derivé de la decisión de negocio porque el Word de la E2 no está en el repo. Hay que cotejarlas con la página 6 de la guía.
- **Período del ranking:** el tablero parte en 2025 completo. Para la recomendación final sugiero ago a dic, igual que en la E1, porque es el único período con tarifas y con el cambio de conexiones. Tú lo decides en el análisis 4.

## 8. Uso de IA (para la declaración del equipo)

Byron usó Claude Code (Opus para planificar y revisar, subagentes Sonnet para implementar) en `visualizaciones.py`, `app.py`, `pruebas_tablero.py`, `grafico_deficiente.py`, `DISENO.md`, `tablero_diseno.ipynb` y este handoff. Se verificó así: 9 de 9 pruebas del tablero y 8 de 8 de integración en OK, la exportación coincide con el control de octubre de José, las seis vistas se revisaron en capturas reales del navegador y la regla de confiabilidad del ranking se corrigió después de comprobar que la primera versión no discriminaba.
