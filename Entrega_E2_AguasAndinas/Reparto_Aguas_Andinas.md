# Aguas Andinas · Reparto del trabajo

**Visualización de Datos | Entrega integrada**

Tenemos que elegir **tres sectores para inspección** y justificar la decisión con datos de continuidad, volúmenes, energía y confiabilidad de las mediciones. El caso es simulado. Debemos distinguir los problemas operacionales de la incertidumbre de los sensores y evitar conclusiones sobre potabilidad o cumplimiento normativo.

| Integrante | Responsabilidad | Páginas de la guía |
|---|---|---|
| Bastian | Limpieza, políticas A/B y calidad | 1, 2 y 5 |
| José | Integración, calendario y seis KPI | 2 a 6 |
| Byron | Diseño y desarrollo del dashboard | 6 y 8 |
| Sepu | Análisis, pruebas con usuarios y síntesis | 7 a 9 |

## Cómo partimos

- [ ] Acordar en el repositorio los nombres de columnas, unidades, claves, filtros y formato de las funciones compartidas. Revisar la E1, el README, el diccionario y los metadatos.
- [ ] Bastian y José preparan una muestra con registros válidos, inválidos y horas ausentes. Byron la usa para armar el tablero y Sepu para preparar los análisis.
- [ ] Sepu coordina desde el inicio a 3–5 participantes externos. Byron reserva tiempo para implementar una mejora entre ambas evaluaciones.

**Acuerdo técnico:** el notebook, el dashboard y la exportación usan las mismas funciones de cálculo y la misma población filtrada. Cada integrante entrega su sección del notebook ejecutada, sus pruebas, fichas y rutas de evidencia para que Sepu pueda integrarlas.

## Bastian · Limpieza y calidad

- [ ] Consolidar los tres lotes y conciliar las 253.404 filas recibidas. Conservar originales, lote, corte, archivo y fila de origen.
- [ ] Implementar R01–R07, R09 y R10. Revisar esquema, números, fechas UTC, copias exactas, conflictos de claves, nulos, categorías, unidades y rangos. Convertir ambos volúmenes a m³ antes de agregar.
- [ ] Incorporar los resultados de R08, R11 y R12 de José. Registrar por regla los campos, población evaluable, incumplimientos, severidad y tratamiento.
- [ ] Definir con José las reglas críticas de la política A y los campos válidos por KPI de la política B. Conservar los motivos de exclusión y separar correcciones, exclusiones y cuarentena.
- [ ] Calcular y documentar incompletitud crítica, duplicación exacta, invalidez, integridad de cruces, latencia excesiva (más de 2 horas) y cobertura analítica. Indicar etapa y denominador.
- [ ] Entregar a José los motivos de exclusión por registro para comparar A/B y a Byron las funciones de calidad para el diagnóstico.
- [ ] Preparar el README y armar el ZIP final.

**Archivos sugeridos:** `limpieza.py`, `calidad.py`, `bitacora.csv`, `cuarentena.csv` y seis fichas de calidad.

## José · Integración y KPI

- [ ] Implementar R08, R11 y R12. Validar claves, vigencias, unicidad sector-hora, conexiones y capacidad. Entregar las alertas a Bastian.
- [ ] Integrar el historial considerando el cambio de octubre, las tarifas de agosto a diciembre y las metas en formato largo. Conciliar filas, claves y sumas antes y después de cada cruce.
- [ ] Construir el calendario anual de 262.800 horas-sector. Distinguir horas válidas, inválidas y ausentes.
- [ ] Generar `telemetria_preparada`, `calendario_sector_hora`, `metas_tidy` y `kpi_por_periodo`. Documentar granularidad, clave, tipos y cobertura temporal.
- [ ] Programar y documentar los seis KPI. Usar la misma población para numerador y denominador, conservar ambos valores y redondear solo al mostrar.
- [ ] Entregar a Sepu la tabla A/B con filas recibidas, copias retiradas, válidos, exclusiones, resultados y diferencias por KPI. Conciliar cantidades, importes y exposición.
- [ ] Preparar `requirements.txt` y el comando para regenerar resultados y abrir el tablero. Pasárselo a Bastian para el README.

| KPI | Unidad o condición |
|---|---|
| Continuidad observada | %, con cobertura y límites ponderados por conexiones |
| Diferencia de volúmenes | % sobre la entrada en m³ |
| Intensidad energética | kWh/m³ de salida, razón de sumas |
| Costo energético | CLP/m³ de salida, agosto a diciembre |
| Horas con presión baja | % de horas válidas bajo 2,5 bar |
| Exposición interrumpida | Conexión-minuto |

**Archivos sugeridos:** `integracion.py`, `indicadores.py`, cuatro tablas preparadas y seis fichas de KPI.

## Byron · Diseño y dashboard en Python

- [ ] Completar la matriz de Munzner para las tres preguntas de la página 6. Justificar al menos dos decisiones de codificación, la jerarquía visual, los principios de Gestalt y la atención preatentiva.
- [ ] Bocetar e implementar de 4 a 6 vistas. Propuesta de seis vistas: resumen ejecutivo, continuidad y cobertura, mapa de calor, energía y volúmenes, ranking y diagnóstico de calidad.
- [ ] Incluir al menos tres filtros, uno de período, y exportar exactamente el resultado visible. Mostrar unidad, período, corte y cobertura.
- [ ] Mostrar las seis métricas de calidad en diagnóstico y al menos tres accesibles desde el resumen. Diferenciar cero, ausencia y valor fuera de rango con etiquetas o símbolos además del color.
- [ ] Crear en Python el gráfico incorrecto y su corrección con el microcaso de hora ausente. Rotular el primero y agregar cobertura y límites en el segundo.
- [ ] Verificar segmentos pequeños, denominador cero y concordancia entre vista y exportación.
- [ ] Guardar la V1, revisar las dificultades detectadas por Sepu, implementar la mejora y conservar la V2. Documentar cómo abrir ambas versiones.

**Archivos sugeridos:** `app.py`, `visualizaciones.py` y anexo de diseño con matriz, boceto y gráficos. Streamlit y Plotly son opciones de implementación.

## Sepu · Análisis, usuarios e informe

### Cuatro análisis obligatorios

- [ ] Comparar continuidad y cobertura por sector y semana. Calcular límites suponiendo 0 y 60 minutos de interrupción en las horas desconocidas, ponderados por conexiones.
- [ ] Separar el efecto de las unidades, el consumo energético y la tarifa sobre el costo por m³. Comparar razón de sumas y promedio de razones.
- [ ] Interpretar presión e interrupciones con el mapa de calor de Byron, dejando visibles las horas ausentes.
- [ ] Elegir tres sectores. Comparar dos criterios de priorización bajo A y B, con y sin umbral de cobertura. Justificar el umbral, explicar los cambios del ranking y vincular las diferencias de al menos tres KPI con las reglas aplicadas.

Comparar al menos tres períodos y dos dimensiones. Informar diferencias absolutas, relativas, brechas en puntos porcentuales y distancia a la meta mensual. Para distribuciones, interpretar media, mediana y percentil 90 e indicar el tamaño de muestra y el mínimo aceptado.

### Pruebas con usuarios y cierre

- [ ] Definir antes de las sesiones la respuesta correcta y el filtro requerido para cada tarea. Cada participante debe priorizar un sector, comparar dos períodos y explicar una alerta de calidad en ambas versiones.
- [ ] Usar la bitácora provista con códigos anónimos. Registrar versión, orden, acierto, tiempo, uso del filtro y dificultad. Alternar el orden cuando sea posible y explicar el efecto del aprendizaje.
- [ ] Comunicar a Byron qué mejorar y medir el resultado en V2. Comparar aciertos, mediana de tiempo de intentos correctos y uso correcto de filtros. Separar intentos y fallos.
- [ ] Redactar tres hallazgos con cifra, comparación, población, límite, acción y filtros para reproducirlos.
- [ ] Preparar la síntesis ejecutiva de máximo tres páginas con recomendación cuantificada, recursos, responsable, evidencia pendiente y criterio de verificación.
- [ ] Integrar el notebook, comparar pandas, R y Power Query en hasta 200 palabras y citar las referencias del método. Consolidar las fichas de efectividad visual, la trazabilidad de la E1 y la declaración y verificación del uso de IA.

**Archivos sugeridos:** `analisis.py`, `analisis_integrado.ipynb`, `sintesis_ejecutiva.pdf`, bitácora de usuarios y `trazabilidad_curso.csv`.

## Seis pruebas técnicas ejecutables

Cada responsable deja el código de prueba y el resultado en el notebook. Usamos casos pequeños y controles sobre el conjunto completo.

| Responsable | Prueba | Resultado esperado |
|---|---|---|
| Bastian | Unidades | 1.000 L de entrada y 800 L de salida dan 20 % de diferencia. Otra entrada de 1 m³ suma 1 m³. |
| Bastian | Reingesta idéntica | Repetir la carga mantiene claves, conteos y KPI dentro de la tolerancia declarada. |
| José | Hora ausente | De dos horas de igual peso, una observada sin corte da 50 % de cobertura, 100 % de continuidad observada y límites de 50–100 %. |
| José | Vigencias | Cada hora usa una sola versión histórica, incluido el cambio de septiembre a octubre. |
| José | Denominador cero | Valor ausente y mensaje «Sin datos». |
| Byron | Filtro vacío | Salida vacía con esquema estable y mensaje «Sin datos», sin errores. |

## Antes de entregar

- [ ] **Todos** completamos las rutas de evidencia de nuestra parte, vinculamos los hallazgos de E1 con reglas, pruebas y vistas, y declaramos cómo verificamos el uso de IA.
- [ ] **Bastian y José** comprueban que el README en la raíz indique cómo ubicar y verificar los datos originales, regenerar resultados y abrir el tablero.
- [ ] **Byron y Sepu** verifican que los tres hallazgos se puedan reproducir en el tablero y que estén las evidencias de V1 y V2.
- [ ] **Todos** probamos desde una carpeta nueva y comparamos un KPI en notebook, tablero y exportación con el mismo período, población y política.
- [ ] **Bastian** reúne código, datos o instrucciones de acceso, dependencias, README, notebook único ejecutado, tablero, PDF, fichas, bitácoras y anexos en `Integrada_Aguas_Andinas_EquipoXX.zip`. Reemplazar XX por el número del equipo.
