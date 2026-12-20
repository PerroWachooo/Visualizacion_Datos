# Protocolo de pruebas con usuarios (Sepu · E2/E3)

**Estado:** protocolo y respuestas de referencia listos; **pendiente de ejecutar** cuando Byron libere la V1 y V2 del tablero en Python (`app.py`).  
**Regla:** registrar únicamente sesiones reales con **3–5 participantes externos** usando códigos anónimos (`P01`…`P05`) en [bitacora_pruebas_usuarios.csv](salidas/tablas/bitacora_pruebas_usuarios.csv). No inventar datos.

## Diseño de sesiones
- Alternar el orden de versión (`V1 -> V2` en participantes impares, `V2 -> V1` en pares cuando sea posible) para controlar el efecto de aprendizaje.
- Medir tiempo en segundos por tarea, acierto (`0` o `1`), uso del filtro requerido (`0` o `1`) y observaciones cualitativas.
- Tras la ronda V1, comunicar a Byron las dificultades detectadas para implementar la mejora en V2 y comparar luego mediana de tiempo de intentos correctos, tasa de acierto y uso correcto de filtros.

## Tareas y respuestas de referencia (datos verificados)

| `tarea_id` | Consigna para el participante | Filtro requerido | `respuesta_referencia` |
|---|---|---|---|
| `T1_priorizar_sector` | Identificar los 3 sectores con menor continuidad observada en 2025 bajo Política B y cobertura >= 93 %. | `politica=B`, `periodo=2025 completo`, `umbral_cobertura>=93%` | `A-S23 (97,41 %), A-S20 (97,45 %), A-S25 (97,47 %)` |
| `T2_comparar_periodos` | Comparar el costo por m³ entre agosto y diciembre de 2025 bajo Política B (o explicar por qué ene–jul no tiene costo). | `politica=B`, `frecuencia=mes`, `rango=ago-dic 2025` | `Ene-jul: Fuera de alcance; razón de sumas global ago-dic = 45,84 CLP/m³` |
| `T3_alerta_calidad` | Explicar qué ocurre con la cobertura e incertidumbre de continuidad en los sectores `A-S26` a `A-S29`. | `politica=B`, `sectores=A-S26..A-S29` | `Cobertura ~89,5 % por 10.660 horas ausentes en ampliación; banda de límites ~10,7 pp (no asumir 0 min)` |
