# Anexo de diseño del tablero · Aguas Andinas

Responsable: Byron Caices · Entrega E2 de Visualización de Datos 2026 S2 · Caso docente con datos 100% simulados, fechas en UTC.

Este anexo explica por qué el tablero está armado como está. Reúne la matriz de Munzner, el boceto, las decisiones de codificación, el par de gráficos deficiente y corregido, y el plan de versiones. El código de los gráficos de este anexo está en [grafico_deficiente.py](grafico_deficiente.py).

## Alcance y fuente de requisitos

Los requisitos salen del enunciado oficial ([Aguas_Andinas_E2_Entrega_Integrada.docx](../04_Aguas_Andinas_alumnos/entregas/Aguas_Andinas_E2_Entrega_Integrada.docx)), de [Reparto_Aguas_Andinas.md](Reparto_Aguas_Andinas.md) y de [trazabilidad_curso.csv](trazabilidad_curso.csv). Los resultados de aprendizaje que cubre esta parte son:

- **IL2.2:** matriz de Munzner (qué, por qué, cómo) para las tres preguntas literales de la página 6.
- **IL3.1:** un gráfico intencionalmente deficiente, el diagnóstico del error y su corrección.
- **IL3.2:** Gestalt, atención preatentiva, marcas y canales.
- **IL5.1:** jerarquía visual, color y filtros.
- **IL5.2:** completitud, consistencia y actualidad con denominadores explícitos, que aquí se ven en la pestaña de diagnóstico.

## Audiencia y decisión

La audiencia principal es la jefatura de operaciones (ficticia), que debe elegir tres sectores para inspección. Necesita ver cuánto de lo que parece un problema de continuidad es realmente evidencia operacional y cuánto es incertidumbre de los sensores, por ejemplo horas sin lectura, unidades mezcladas o lecturas inválidas. Un segundo lector es el equipo de terreno, que usa el detalle por sector y día para decidir qué revisar primero.

El tablero no dice nada sobre potabilidad ni cumplimiento regulatorio. Las metas y las presiones son supuestos docentes. Cada vista muestra la cobertura junto a la cifra principal para que nadie lea un valor sin saber cuánta evidencia lo respalda.

## Matriz de Munzner

| Pregunta | Qué (datos) | Por qué (tarea) | Cómo (idioma) | Vista del tablero |
|---|---|---|---|---|
| **P1.** ¿Qué sectores combinan menor continuidad y mayor exposición interrumpida? | Tabla sector-hora convertida a una tabla por sector con 30 filas. Atributos: sector (categórico), continuidad, diferencia de volúmenes, intensidad, costo y exposición interrumpida (cuantitativos), cobertura (cuantitativo) y tipo de inspección (ordinal derivado). | Identificar los extremos (los tres peores) y compararlos entre sí, distinguiendo si destacan por operación o por baja confiabilidad de medición. | Barras horizontales ordenadas por valor, que usan posición en escala común. El color acento marca solo el top 3. Se reduce por agregación (de sector-hora a sector), se filtra por período, política y umbral de cobertura. | 5 Ranking, con apoyo del resumen (pestaña 1). |
| **P2.** ¿Cuánto cambia la interpretación al incorporar horas desconocidas? | Grilla sector × hora con estado de la lectura (observada válida, observada inválida, ausente). Atributos: sector (categórico), tiempo (ordenado), continuidad horaria (cuantitativo), estado (ordinal) y conexiones como peso. | Localizar los períodos y sectores bajo la meta y cuantificar la incertidumbre (brecha entre límite inferior 60 min y superior 0 min en horas desconocidas). | Línea con banda de límites y línea de referencia de la meta, más una grilla sector × día/hora donde la luminancia codifica cantidad y ∅/× marcan ausencias e invalidez. Se agrega por semana, mes o total. | 2 Continuidad y cobertura, 3 Mapa de calor. |
| **P3.** ¿Dónde coinciden mayor intensidad energética y mayor diferencia de volúmenes? | Tabla sector-hora con volúmenes de entrada y salida en m³, energía en kWh, tarifa en CLP/kWh (solo agosto a diciembre) y banderas de calidad. Atributos cuantitativos con unidad y una condición de validez por fila. | Comparar sectores y períodos, descubrir valores atípicos donde coinciden alta intensidad y alta diferencia de volúmenes, y explicar cuánto cambia la razón al excluir filas dudosas. | Pequeños múltiplos con un panel por indicador y escala propia, sin doble eje. Se filtra por política A o B y se muestra al lado la métrica de calidad correspondiente. | 4 Energía y volúmenes, 6 Diagnóstico de calidad. |

## Vistas del tablero

El tablero tiene una barra lateral de filtros común y seis pestañas. El boceto completo está en [byron_boceto_tablero.png](salidas/figuras/byron_boceto_tablero.png). Cada pestaña lleva un botón para descargar CSV y una leyenda de lectura con unidad, período, corte y cobertura.

![Boceto del tablero](salidas/figuras/byron_boceto_tablero.png)

| Pestaña | Pregunta que responde | Contenido |
|---|---|---|
| 1. Resumen ejecutivo | ¿Cuál es la situación y qué tres sectores miro primero? | Seis fichas de KPI, tres métricas de calidad accesibles desde el resumen y el top 3 con su tipo de inspección. |
| 2. Continuidad y cobertura | ¿Cuándo cae la continuidad bajo la meta y con cuánta evidencia? | Línea de continuidad con banda de límites, meta de 99,5% y barras de cobertura con el umbral elegido. |
| 3. Mapa de calor | ¿Dónde se concentran los problemas y las horas sin lectura? | Grilla sector × día con luminancia, celdas ausentes en gris con ∅ y celdas inválidas con ×. |
| 4. Energía y volúmenes | ¿Se explican el costo y la diferencia por la operación o por la medición? | Tres pequeños múltiplos: intensidad kWh/m³, costo CLP/m³ y diferencia de volúmenes. |
| 5. Ranking | ¿Qué tres sectores se inspeccionan y de qué tipo? | Barras ordenadas, top 3 resaltado, sectores de cobertura baja rotulados y tipo operación o sensor. |
| 6. Diagnóstico de calidad | ¿Cuánto podemos confiar en los datos? | Las seis métricas de calidad como numerador de denominador, con su etapa. |

El orden sigue la lectura de una jefatura. Primero el veredicto, luego el porqué en continuidad y mapa de calor, después las explicaciones alternativas en energía y calidad. El ranking queda en quinto lugar porque conviene haber visto la cobertura antes de aceptar una prioridad, aunque el resumen ya adelanta el top 3.

Para decidir el tipo de inspección se usa la regla D-02 de la E1. El puntaje de prioridad usa solo señales operacionales (continuidad, diferencia de volúmenes y energía), y la confiabilidad de la medición decide si se inspecciona la operación o el sensor. Así un sector no entra al top 3 solo porque sus sensores fallen.

## Decisiones de codificación

**1. Posición en escala común para comparar sectores.** El ranking usa barras horizontales ordenadas por valor y que parten de cero. La posición sobre un eje común es el canal que mejor se compara con precisión según Munzner, mejor que el color o el área. Las etiquetas largas de sector caben mejor en horizontal y el orden por valor evita que el lector tenga que buscar el máximo.

**2. Mapa de calor con luminancia y símbolos redundantes.** En la grilla sector × día la cantidad se codifica con luminancia de un solo tono azul, porque la luminancia es un canal ordenado y el matiz no lo es. Las horas ausentes van en gris claro con el símbolo ∅, las inválidas con ×, y un cero real se pinta con su color numérico, el más claro de la escala. Así nunca depende solo del color distinguir "no hubo lectura" de "no hubo interrupción".

**3. Línea con banda de incertidumbre y meta como referencia.** La continuidad se muestra como línea que se corta donde no hay datos, con una banda entre el límite inferior (supone 60 minutos de corte en las horas desconocidas) y el superior (supone 0 minutos), ponderados por conexiones. Un único número sugiere una precisión que los datos no tienen. La meta va como línea de referencia punteada y no como otra serie.

**4. Pequeños múltiplos en vez de doble eje.** Intensidad (kWh/m³), costo (CLP/m³) y diferencia (%) tienen unidades distintas. Un doble eje permitiría hacerlas coincidir o cruzarse a voluntad cambiando una escala, y eso sugiere relaciones que no existen. Con tres paneles que comparten el eje del tiempo, cada uno con su escala, se compara la forma sin inventar correlaciones.

**5. La política A o B como filtro y no como dos colores.** Comparar políticas es una decisión de población, no un atributo de la observación. Mostrarlas como dos colores en cada gráfico duplicaría los elementos y gastaría el color, que ya tiene un significado fijo. Con el filtro, el lector cambia de política y ve cómo se mueve el ranking, y la cifra de horas válidas junto a cada KPI cambia con ella.

## Jerarquía visual

El tablero se lee de arriba abajo y de izquierda a derecha. Lo primero es el título de cada gráfico, que afirma un hallazgo con cifra. Lo segundo es el valor principal, en tamaño grande dentro de la ficha. Lo tercero es la cobertura que lo acompaña, en tamaño menor. Al final quedan la leyenda de lectura y el botón de descarga, en gris, porque son de apoyo. Los filtros están siempre a la izquierda y no compiten con el contenido porque son un bloque gris uniforme.

## Gestalt

- **Proximidad:** cada ficha de KPI se pega a su cobertura y a su unidad, de modo que se lean como un solo objeto. Las métricas de calidad quedan separadas por un espacio mayor de las fichas de KPI.
- **Similitud:** el mismo color significa lo mismo en todas las vistas. El acento azul marca lo que afirma el título o el top 3, el rojo teja marca incumplimiento de meta o problema de calidad, y el gris claro marca ausencia.
- **Cierre y recinto:** las fichas, las pestañas y los paneles de los pequeños múltiplos están dentro de recuadros, lo que agrupa sin necesitar más etiquetas.
- **Continuidad:** una línea con huecos comunica que falta información. Por eso no se interpola y por eso el gráfico deficiente, que une todo con una línea continua, engaña.

## Atención preatentiva

Solo los elementos que importan para la decisión usan color con matiz: el top 3 en azul acento y lo que queda bajo la meta o con problemas de calidad en rojo teja. Todo lo demás va en grises neutros. Con esa regla el ojo encuentra los elementos relevantes en una fracción de segundo, sin tener que leer. Si todas las barras tuvieran color, el matiz dejaría de distinguir algo y habría que buscar uno por uno.

Las marcas son puntos y líneas para la tendencia, barras para la comparación y celdas para la grilla. Los canales son posición (el principal, para cantidad), luminancia (cantidad en el mapa de calor), matiz (solo para categoría de alerta) y forma del símbolo (∅ y ×) para estados de la lectura.

## Color y accesibilidad

| Uso | Color | Código |
|---|---|---|
| Neutro, todo lo que no es el mensaje | gris | #9AA0A6 |
| Acento, lo que afirma el título | azul | #1F6FB2 |
| Alerta, incumplimiento o problema de calidad | rojo teja | #C8553D |
| Ausente, sin lectura | gris muy claro | #E6E6E6 |

El par azul y rojo teja se distingue para las formas comunes de daltonismo porque difiere mucho en luminancia además del matiz. Aun así el color nunca va solo. El estado de una celda se repite con un símbolo (∅ o ×), los sectores de cobertura baja llevan trama y una etiqueta de texto, y el top 3 lleva su posición numerada. Los textos más pequeños mantienen contraste suficiente sobre fondo blanco.

## Cero, ausencia y fuera de rango

| Caso | Codificación | Etiqueta |
|---|---|---|
| Cero real (por ejemplo 0 minutos de interrupción) | Valor numérico con el color que le corresponde en la escala | "0" |
| Hora ausente (sin lectura) | Celda gris #E6E6E6 con ∅, hueco en la línea | "ausente" o "Sin lectura" |
| Lectura inválida (incumple reglas) | Celda con borde de alerta y ×, no entra al cálculo | "inválida" |
| Valor fuera de rango plausible | Marca de alerta y etiqueta, se conserva visible pero no se promedia en silencio | "fuera de rango" |
| Fuera de alcance (por ejemplo costo antes de agosto) | Sin color y sin cero, con guion | "Fuera de alcance" |
| Denominador cero o filtro vacío | Sin número, con mensaje en lugar del gráfico | "Sin datos" |

## Gráfico deficiente y corrección

El microcaso usa datos reales del calendario preparado (`salidas/datos/calendario_sector_hora.parquet`). El script busca entre agosto y diciembre de 2025 el sector-día con más horas ausentes que aún tenga horas válidas, una hora inválida y algún corte. El resultado es **A-S27 el 13 de diciembre de 2025 (UTC)**. De sus 24 horas, 13 son observadas válidas, 10 están ausentes y 1 es observada inválida.

![Gráfico deficiente](salidas/figuras/byron_grafico_deficiente.png)

![Gráfico corregido](salidas/figuras/byron_grafico_corregido.png)

La versión lado a lado está en [byron_par_deficiente_corregido.png](salidas/figuras/byron_par_deficiente_corregido.png).

**Error nombrado:** horas ausentes pintadas como 0 (ausencia confundida con interrupción total). El gráfico deficiente reemplaza los valores faltantes por cero con `fillna(0)` y une todos los puntos con una línea continua. Además lleva un título genérico ("Continuidad horaria"), sin unidad de fecha ni cobertura.

**Efecto en la lectura:** 11 de las 24 horas (10 ausentes y 1 inválida) aparecen como caídas a 0 %, como si hubiera ocurrido una interrupción total. El promedio aparente del día baja a 51,0 %, cuando la continuidad observada es 94,2 %. Esta mezcla infla la interrupción aparente y confunde incertidumbre de medición con evidencia operacional. Es además el peor escenario posible, porque 51,0 % coincide exactamente con el límite inferior del día, el que supone 60 minutos de corte en todas las horas desconocidas.

**Corrección aplicada:**

- La línea no se interpola y queda con huecos donde no hay lectura válida.
- Las horas ausentes son bandas grises #E6E6E6 con el símbolo ∅, y la hora inválida lleva × y una banda tenue.
- Una banda azul muestra los límites del día, 51,0 % a 96,9 %, ponderados por conexiones, con la continuidad observada de 94,2 % marcada dentro.
- La meta de 99,5 % queda como línea punteada.
- El título afirma el hallazgo con sus cifras ("A-S27 observó 13 de 24 horas: continuidad observada 94,2%, límites 51,0 a 96,9%") y el subtítulo declara unidad, fecha UTC, denominador (13 horas válidas de 24) y cobertura de 54,2%.
- Cada versión lleva su rótulo, DEFICIENTE o CORREGIDO.

Cifras que imprime el script, recalculadas desde el parquet:

| Dato | Valor |
|---|---|
| Sector y día | A-S27, 2025-12-13 UTC |
| Horas válidas, ausentes, inválidas | 13, 10 y 1 (de 24) |
| Cobertura | 54,17 % (simple y ponderada por conexiones coinciden, porque el peso es constante en el día) |
| Continuidad observada | 94,23 % |
| Límites | 51,04 % a 96,88 % |
| Promedio aparente de la versión deficiente | 51,04 % |

El gráfico corregido incluye además el microcaso de hora ausente de la prueba de José. Con dos horas de igual peso, una observada sin corte y otra ausente, se obtiene cobertura de 50 %, continuidad observada de 100 % y límites de 50 % a 100 %. La lección es que una continuidad observada de 100 % no significa que se conozca el 100 % del tiempo.

## Filtros, exportación y verificación

La barra lateral tiene seis filtros:

1. Período desde y hasta en UTC, obligatorio, con intervalo semiabierto [desde, hasta).
2. Sectores, de selección múltiple.
3. Política A o B.
4. Frecuencia (total, mes o semana).
5. Umbral de cobertura.
6. Criterio de ranking: percentiles (promedio de los percentiles de peor continuidad, diferencia e intensidad, como en la decisión D-02 de la E1) o brecha (distancia en puntos porcentuales a la meta de continuidad).

En el mapa de calor se elige además el grano: hora, día o semana. Con el grano horario cada celda es una sector-hora y cada hora ausente aparece como ∅. Solo se permite para períodos de hasta 31 días, porque el año completo tendría 262.800 celdas. Con grano diario ninguna celda queda totalmente ausente en estos datos (el máximo es 14 horas ausentes en un día), así que la ausencia parcial se lee en el texto de ayuda de cada celda y en la tabla exportable.

El tipo de inspección del ranking separa operación de sensor. Un sector se marca como sensor/medición si su cobertura queda bajo el umbral elegido o 5 pp bajo la mediana de los sectores, o si su invalidez supera 2 veces la mediana. Elegí una regla relativa porque un umbral fijo de 1 % no discriminaba: con la política A los 30 sectores lo superan (mínimo 1,5 %) y con B ninguno (máximo 0,26 %). Con la regla relativa, A marca A-S20 a A-S29, lo mismo que la señal de medición H1 de la E1, y B marca A-S26 a A-S29, que son los de menor cobertura (cerca de 89,5 %).

La exportación descarga exactamente la tabla visible, con el mismo filtro y la misma política, usando las funciones de [indicadores.py](indicadores.py) que también usan el notebook y el tablero. La leyenda de cada vista dice unidad, período, corte y cobertura.

Las pruebas viven en `pruebas_tablero.py` y cubren estos casos:

- Filtro vacío: salida vacía con esquema estable y mensaje "Sin datos", sin errores.
- Denominador cero: valor ausente y mensaje "Sin datos", no un cero.
- Segmento pequeño: un sector durante un día produce KPI, ranking, mapa y métricas sin errores y con sus denominadores.
- Concordancia con [control_octubre.csv](salidas/evidencias/control_octubre.csv): el tablero y la exportación reproducen los valores de control de octubre para la misma población.

## Versiones V1 y V2

La V1 es `app_v1.py` (importa `visualizaciones_v1.py`) y queda congelada como evidencia. La V2 vive en `app.py` (con `visualizaciones.py`) e implementa mejoras basadas directamente en la Ronda 1 de pruebas reales con 3 participantes (`P01`–`P03`, 9 intentos, 77,8 % de aciertos, mediana 73,0 s):

**Cambios V1 a V2:**
1. **Período rápido en barra lateral (`app.py`):** en V1, `P02` falló T1 al dejar el rango anual por defecto en vez de agosto–diciembre. En V2 se añadió el selector rápido *"Todo 2025 / Ago–Dic 2025 (con tarifas) / Personalizado"*.
2. **Selección rápida de sector (`app.py`):** en V1, 2 de 3 participantes (`P01` en celular y `P02` en tablet) no pudieron scrollear hasta `A-S28` entre los 30 chips del `multiselect` (`P02` falló T3). En V2 se añadió *"Todos (30) / Un sector / Personalizado"*, evitando chips en la vista por defecto y ofreciendo un `selectbox` directo para inspeccionar un sector.
3. **Umbral de cobertura numérico (`app.py`):** en V1, `P02` modificó accidentalmente el `slider` al deslizar la barra lateral táctil en tablet. En V2 se reemplazó por `number_input` (paso de 5 pp).
4. **Gráfico de `Ranking` bajo umbral (`visualizaciones.py`):** cuando todos los sectores filtrados quedan bajo el umbral (ej. `A-S28` solo), V2 muestra la barra de cobertura rotulada (`sensor/medición`) en lugar de `"Sin datos"`, manteniendo consistencia con la tabla inferior.
5. **Eje X de `Diagnóstico de calidad` (`visualizaciones.py`):** se ajustó de `[0, 135]` a `[0, 105]` con marcas hasta `100 %` para eliminar la escala visual artificial sobre `100 %`.

## Referencias

- Munzner, T. (2014). *Visualization Analysis and Design*. CRC Press.
- Wickham, H. (2014). Tidy Data. *Journal of Statistical Software*, 59(10), 1-23.
- Documentación de pandas, en particular `melt`, `merge` y `groupby`.

## Uso de IA

Usé Claude Code, con Opus como orquestador y subagentes Sonnet, para redactar este anexo y el script de los gráficos. La verificación consistió en que las cifras del par deficiente y corregido las recalcula el script desde el parquet (no las escribí a mano), en revisar visualmente cada figura para comprobar que las etiquetas se lean y no se superpongan, y en comparar el texto con los archivos del repositorio. La declaración completa del equipo está en el documento de uso de IA de la entrega.
