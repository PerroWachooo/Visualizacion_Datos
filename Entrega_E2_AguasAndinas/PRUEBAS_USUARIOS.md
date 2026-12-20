# Protocolo de pruebas con usuarios (Sepu · E2/E3)

**Estado:** tablero **V1 congelado** (`app_v1.py`) listo para correr la **Ronda 1** con **3–5 participantes externos** (`P01`–`P05`).  
**Regla:** registrar únicamente sesiones reales en [bitacora_pruebas_usuarios.csv](salidas/tablas/bitacora_pruebas_usuarios.csv). No inventar participantes ni tiempos.

## Cómo abrir la V1 congelada
Desde `Entrega_E2_AguasAndinas/`:
```bash
streamlit run app_v1.py
```

## Diseño de sesiones (V1 y V2)
- Alternar el orden cuando esté disponible V2 (`P01, P03, P05`: `V1 -> V2`; `P02, P04`: `V2 -> V1`) para controlar el efecto de aprendizaje. Si V2 aún no está lista, ejecutar la Ronda 1 sobre `app_v1.py` y entregar a Byron el listado de dificultades observadas.
- Para cada tarea registrar: `participante_anonimo`, `version` (`V1` o `V2`), `orden_version`, `tarea_id`, `respuesta_referencia`, `respuesta_observada`, `acierto_0_1`, `tiempo_segundos`, `filtro_requerido_0_1`, `filtro_usado_0_1`, `observacion`.

## Tareas y respuestas de referencia (alineadas con `protocolo_tareas_usuarios.csv`)

| `tarea_id` | Consigna | Filtro requerido | `respuesta_referencia` | Criterio de acierto |
|---|---|---|---|---|
| `T1` | Usando el tablero, indique qué sector debería inspeccionarse primero en agosto a diciembre de 2025 y si la inspección es de operación o de sensor. | Período `2025-08-01` a `2025-12-31`, política `B`, umbral `80 %`, criterio `percentiles`, pestaña `Ranking` | `A-S20, inspección de operación (puntaje 93,6, cobertura 91,7 %)` | Nombra `A-S20` y `operación`. Nombrar `A-S25` o `A-S23` sin filtrar período cuenta como error de filtro. |
| `T2` | Compare la continuidad de `A-S20` en julio y en octubre de 2025. ¿Subió o bajó y en cuántos puntos porcentuales? | Sector `A-S20`, frecuencia `mes`, período que incluya julio y octubre, pestaña `Continuidad y cobertura` | `Bajó de 98,43 % a 96,84 %, unos 1,6 pp. En octubre la cobertura es 92,3 % y el rango posible va de 89,4 % a 97,1 %` | Dirección correcta y diferencia entre `1,4` y `1,8` pp. Mencionar cobertura o rango suma como interpretación completa. |
| `T3` | En agosto a diciembre de 2025 el sector `A-S28` aparece con inspección de sensor/medición. Explique con el tablero por qué. | Sector `A-S28`, período `2025-08-01` a `2025-12-31`, pestañas `Ranking` y `Diagnóstico de calidad` | `Su cobertura analítica es 75,9 % (2.787 de 3.672 horas), bajo el umbral de 80 %. Además la latencia excesiva llega a 21,0 % y la invalidez a 8,7 %` | Menciona cobertura bajo el umbral con su cifra aproximada. Mencionar solo latencia sin cobertura es `0`. |
