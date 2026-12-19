# Guion de presentación: Diagnóstico E1 Aguas Andinas

Texto para 15 diapositivas. Sigue los nueve puntos de Diagnostico.pdf. Las notas para exponer y las indicaciones visuales acompañan al texto que se proyecta.

## Contexto de la presentación

El enunciado plantea una decisión: priorizar tres sectores para inspección considerando continuidad, diferencia de volúmenes, energía y confiabilidad de medición. La E1 diagnostica la utilidad y las limitaciones de los datos para esa decisión. El dashboard corresponde a una etapa posterior.

Los datos abarcan 2025 y son completamente simulados. Agosto–diciembre es el período del ranking porque dispone de tarifas de energía. El diagnóstico propone A-S20 y A-S25 para inspeccionar primero los sensores, y A-S10 para revisar la operación. Los documentos del curso aportan contexto y requisitos académicos. El contenido que se presenta corresponde al diagnóstico entregado.

## Diapositiva 1. Diagnóstico de continuidad y eficiencia operacional

**Texto para la diapositiva**

Entrega E1 · Caso Aguas Andinas

Priorización de tres sectores para inspección

Byron Caices, Bastián Brito, Benjamín Sepúlveda y José Marin

Visualización de Datos · Profesor Viktor Tapia

Datos y metas simulados con fines docentes · Período analizado: 2025

**Visual:** portada de texto. No necesita una fotografía. Mantener visible la aclaración sobre los datos simulados.

**Para exponer:** “Este diagnóstico evalúa cómo utilizar datos de continuidad, volúmenes y energía para asignar tres inspecciones. La recomendación considera también la confiabilidad de las mediciones, porque un problema de registro puede modificar la prioridad de un sector”.

**Fuente:** Diagnostico.pdf, página 1.

## Diapositiva 2. Audiencias y decisión

Punto 1 del diagnóstico, primera diapositiva.

**Texto para la diapositiva**

- **Audiencia ejecutiva:** jefatura de operaciones y planificación. Asigna las tres inspecciones y los recursos.
- **Audiencia operacional:** equipos de terreno, telemetría y mantenimiento. Define qué revisar y qué evidencia recolectar.
- **Decisión:** seleccionar tres sectores considerando continuidad, diferencia de volúmenes, energía y confiabilidad de medición.

**Visual:** texto en dos columnas para comparar las audiencias. Destacar la decisión al pie. No necesita una imagen.

**Para exponer:** “La jefatura necesita prioridades comparables y conocer su incertidumbre. El equipo de terreno necesita traducir esa prioridad en una revisión concreta: por ejemplo, contrastar medidores o revisar el bombeo”.

**Fuente:** Diagnostico.pdf, página 1.

## Diapositiva 3. Preguntas que orientan el análisis

Punto 1 del diagnóstico, segunda diapositiva.

**Texto para la diapositiva**

| Pregunta | Medición | Acción asociada |
|---|---|---|
| ¿Qué sectores quedan bajo la meta docente de continuidad? | Continuidad ponderada y límites para horas desconocidas, frente a 99,5% | Priorizar o recolectar más evidencia |
| ¿Dónde es mayor la diferencia entre entrada y salida? | Diferencia porcentual sobre el volumen de entrada, en m³ | Revisar balance y medidores |
| ¿Qué tres sectores conviene inspeccionar? | Ranking operacional con y sin filtro de cobertura | Asignar las inspecciones |

**Visual:** usar la tabla como contenido principal. Agregar al pie: “Continuidad y volúmenes: ene–dic 2025. Ranking: ago–dic 2025”.

**Para exponer:** “Cada pregunta se conecta con una acción. Para continuidad consideramos las horas desconocidas. Para volúmenes normalizamos las unidades. Finalmente combinamos los indicadores y comprobamos si la recomendación cambia al exigir una cobertura mínima”.

**Fuente:** Diagnostico.pdf, página 1.

## Diapositiva 4. Inventario y alcance de los datos

Punto 2 del diagnóstico.

**Texto para la diapositiva**

| Lote | Período de 2025 | Filas recibidas | Corte UTC |
|---|---|---:|---|
| Base | Enero–junio | 130.972 | 08-07-2025 |
| Actualización | Julio | 22.432 | 08-08-2025 |
| Ampliación | Agosto–diciembre | 100.000 | 08-01-2026 |

- **253.404 filas físicas**, con repeticiones, y **30 sectores**.
- Cada observación representa un sector durante una hora UTC.
- La grilla anual espera **262.800 sector-horas**.
- El historial de sectores, las tarifas y las metas complementan la telemetría.

**Visual:** tabla de tres filas. No agregar el inventario completo de ocho archivos a la lámina.

**Para exponer:** “Una fila física no equivale necesariamente a una observación válida. Por eso distinguimos registros recibidos, sectores y horas esperadas. En agosto–diciembre esperamos 110.160 sector-horas y recibimos 100.000 filas. Cada lote conserva su fecha de corte. El historial aporta las conexiones vigentes, que cambian desde octubre. Las tarifas cubren solamente agosto–diciembre. El diagnóstico registra procedencia y verificación SHA-256 de los archivos”.

**Fuente:** Diagnostico.pdf, página 1.

## Diapositiva 5. Clasificación de los problemas de calidad

Punto 3 del diagnóstico, primera diapositiva.

**Texto para la diapositiva**

| Categoría | Ejemplos | Tratamiento propuesto |
|---|---|---|
| Formatos recuperables | Coma decimal, fecha dd/mm y espacios en categorías | Normalizar con reglas documentadas |
| Defectos sin recuperación del valor original | Fechas imposibles, unidad desconocida y volúmenes inválidos | Excluir del indicador afectado y registrar |
| Copias exactas | 764 filas repetidas | Conservar una copia por medición |
| Extremos plausibles | Presiones y energías atípicas | Marcar y revisar |
| Ausencias estructurales | Tarifas antes de agosto | Respetar el alcance temporal |

**Visual:** tabla. Al pie: “27 reglas de calidad evaluadas por lote”.

**Para exponer:** “La clasificación determina el tratamiento. Un formato documentado permite recuperar la lectura. Una unidad desconocida impide convertir el volumen. Un valor extremo puede reflejar una situación operacional y requiere revisión. Las tarifas anteriores a agosto quedan fuera del alcance del costo”.

**Fuente:** Diagnostico.pdf, página 2.

## Diapositiva 6. Calidad de los datos e impacto en los indicadores

Punto 3 del diagnóstico, segunda diapositiva.

**Texto para la diapositiva**

Métricas de calidad · Enero–diciembre de 2025

| Métrica | Numerador / denominador | Resultado |
|---|---:|---:|
| Cobertura de lecturas válidas | 251.682 / 262.800 sector-horas | 95,8% |
| Copias exactas | 764 / 253.404 filas | 0,30% |
| Unidad desconocida | 250 / 253.404 filas | 0,10% |
| Salida superior a entrada | 350 / 248.160 filas evaluables | 0,14% |
| Interrupción fuera de 0–60 minutos | 350 / 253.404 filas | 0,14% |
| Atraso de carga mayor a 2 horas | 34.016 / 253.051 filas con fechas válidas | 13,4% |

Los faltantes y las unidades incorrectas pueden distorsionar la prioridad de inspección.

**Visual:** usar esta tabla y mantener visibles los denominadores. No agregar otro gráfico a esta diapositiva.

**Para exponer:** “Cada porcentaje utiliza la población en que podemos evaluar su regla. La cobertura anual de 95,8% oculta que agosto–diciembre alcanza 90,3%. Además, tratar litros como metros cúbicos reduce artificialmente la intensidad energética de 0,265 a 0,0015 kWh/m³ en el análisis anual. Los faltantes tampoco se distribuyen de manera uniforme: A-S26 a A-S29 tienen aproximadamente 76% de cobertura en agosto–diciembre”.

**Fuente:** Diagnostico.pdf, páginas 1–3. Cobertura de ago–dic calculada como (110.160 − 10.660) / 110.160.

## Diapositiva 7. Diferencia de volúmenes y continuidad

Punto 4 del diagnóstico, primera diapositiva. Hallazgos H1 y H2.

**Texto para la diapositiva**

Agosto–diciembre de 2025

**H1. Mayor diferencia de volúmenes en A-S20 a A-S29**

- Diferencia de **24,0%**, frente a **15,0%** en los demás sectores.
- El grupo concentra los **2.200 volúmenes vacíos** del período.
- Acción: comenzar por el contraste de los medidores.

**H2. Los 30 sectores quedan bajo la meta docente**

- Incluso con 0 minutos de corte en las horas desconocidas, los límites superiores están entre **96,49% y 98,97%**, bajo **99,5%**.
- Acción: priorizar por posición relativa y distinguir mantenimiento de operación normal.

**Visual:** usar el panel de comparación por sector de `T4_d_segmentos.png`. A su lado, destacar “30 de 30 bajo la meta docente”. Si el gráfico completo reduce demasiado el texto, reservar su evolución mensual para el apoyo oral. Conservar período, unidades y fuente.

**Para exponer:** “El primer hallazgo combina una diferencia de volúmenes elevada con problemas de registro. Una pérdida real y un cambio en la medición son explicaciones posibles que requieren evidencia. El segundo hallazgo muestra que la meta no distingue prioridades: incluso el escenario más favorable queda bajo ella. Los límites 0/60 representan escenarios extremos, sin asignar probabilidades”.

**Fuente:** Diagnostico.pdf, páginas 2–3. Figura en `Entrega_E1_AguasAndinas/E1/salidas/figuras/`.

## Diapositiva 8. Confiabilidad del período y costo energético

Punto 4 del diagnóstico, segunda diapositiva. Hallazgos H3 y H4.

**Texto para la diapositiva**

**H3. Agosto–diciembre presenta menor confiabilidad**

- **21,4%** de lecturas con atraso mayor a 2 horas, frente a **8,3%** en enero–junio.
- **10.660 sector-horas** sin lectura válida de **110.160** esperadas.
- Acción: acompañar cada KPI con su cobertura.

**H4. El aumento del costo se concentra en la tarifa**

- El costo aumenta de **34,89 a 40,40 CLP/m³** entre agosto y diciembre: **15,8%**.
- La descomposición atribuye cerca del **96% del alza** al efecto tarifa.
- Acción: separar tarifa y energía por m³, y calcular la razón de sumas.

**Visual:** `T2_atraso_carga.png` y el panel derecho de `T4_costo_m3.png`, uno por hallazgo. Si se muestran ambos, dedicar la mayor parte de la lámina a los gráficos y trasladar las acciones a la exposición oral. No mezclar las unidades de sus ejes.

**Para exponer:** “El período con tarifas disponibles también es el menos confiable en cobertura y oportunidad. Eso condiciona la lectura de los indicadores. En costos, la descomposición del escenario indica que la tarifa explica la mayor parte del aumento. Para todo agosto–diciembre, dividir el costo total por el volumen total entrega 37,61 CLP/m³. Promediar las razones horarias entrega 38,28, porque asigna igual peso a horas con distinto volumen”.

**Fuente:** Diagnostico.pdf, página 3. Figuras en `Entrega_E1_AguasAndinas/E1/salidas/figuras/`.

## Diapositiva 9. Método de priorización

Punto 5 del diagnóstico, primera diapositiva.

**Texto para la diapositiva**

- **Puntaje:** promedio de percentiles de continuidad, diferencia de volúmenes y energía, orientados hacia mayor prioridad.
- **Criterio energético:** promedio de los percentiles de kWh/m³ y CLP/m³.
- **Cobertura mínima del ranking:** 80%. A-S26 a A-S29 quedan fuera de la comparación por su cobertura cercana a 76%.
- **Tipo de inspección:** primero sensores si la proporción de filas con defecto supera aproximadamente 4,6%, equivalente a dos veces la mediana.

**Visual:** explicación de texto. Agregar al pie: “Las tres prioridades se mantienen con y sin filtro, y con umbrales de 80%, 85% y 90%”.

**Para exponer:** “El puntaje combina tres criterios con igual peso. La energía integra dos indicadores dentro de un solo criterio. La confiabilidad define el tipo de inspección. El umbral de cobertura de 80% permite comparar los sectores mejor observados y mantener a los de menor cobertura como prioridad de recuperación de información. Ningún sector alcanza 95% de cobertura en este período, por lo que ese umbral dejaría el ranking sin candidatos”.

**Fuente:** Diagnostico.pdf, página 3.

## Diapositiva 10. Tres inspecciones propuestas

Punto 5 del diagnóstico, segunda diapositiva.

**Texto para la diapositiva**

Agosto–diciembre de 2025

| Prioridad | Sector | Evidencia principal | Inspección propuesta |
|---|---|---|---|
| 1 | A-S20 | Continuidad observada 96,3%. Diferencia de volúmenes 24,0%. Lecturas con defecto 9,3% | Contrastar medidores de entrada y salida y revisar transmisión |
| 2 | A-S25 | Continuidad observada 96,9%. Diferencia 24,0%. Lecturas con defecto 9,1% | Contrastar medidores y revisar presión |
| 3 | A-S10 | Intensidad 0,324 kWh/m³. Costo 43,7 CLP/m³. Lecturas con defecto 2,3% | Revisar bombeo, horarios de bombas y presión |

A-S26 a A-S29 requieren recuperar la transmisión para mejorar su evaluación.

**Visual:** tabla principal. Destacar visualmente las filas de revisión de sensores y la fila de revisión operacional sin añadir una fotografía.

**Para exponer:** “A-S20 y A-S25 combinan señales operacionales desfavorables con más de 9% de lecturas defectuosas. La primera inspección busca contrastar la medición. A-S10 destaca por energía: sus 0,324 kWh/m³ y 43,7 CLP/m³ superan las medianas de 0,263 y 38,6. Allí proponemos revisar la operación. La estabilidad de los tres primeros lugares respalda la selección frente a los filtros evaluados”.

**Fuente:** Diagnostico.pdf, página 3.

## Diapositiva 11. Límites de interpretación

Punto 6 del diagnóstico.

**Texto para la diapositiva**

- Los datos y las metas son simulados. Las conclusiones se restringen al caso docente.
- Las horas desconocidas amplían los límites de continuidad y pueden afectar la comparación entre sectores.
- Las asociaciones entre presión, energía e interrupciones requieren evidencia adicional para establecer causas.
- Los umbrales de atraso mayor a 2 horas y presión menor a 3,0 bar corresponden a decisiones del grupo.

**Visual:** texto. No necesita tabla ni imagen.

**Para exponer:** “El diagnóstico apoya una prioridad de revisión. La diferencia entre entrada y salida tiene varias explicaciones posibles, y el modelo omite almacenamiento y transferencias. Tampoco permite evaluar potabilidad o cumplimiento regulatorio. Además, los percentiles amplifican diferencias pequeñas entre sectores cercanos a 15% de diferencia de volúmenes. En A-S10, la evidencia principal para priorizar es su energía”.

**Fuente:** Diagnostico.pdf, páginas 3–4.

## Diapositiva 12. Plan de limpieza para la E2

Punto 7 del diagnóstico.

**Texto para la diapositiva**

| Acción | Aplicación |
|---|---|
| Normalizar formatos y unidades | Coma decimal, fechas, categorías y conversión de L a m³ |
| Deduplicar | Conservar una copia de cada medición repetida |
| Excluir del KPI afectado | Fechas, sectores, volúmenes o unidades inválidos |
| Tratar interrupciones inválidas como desconocidas | Incorporarlas a los límites 0/60 minutos |
| Marcar para revisión | Extremos de presión y energía, atrasos y cargas anteriores al evento |
| Respetar ausencias y vigencias | Mantener horas ausentes, tarifas desde agosto y conexiones vigentes |

Conservar los originales y registrar cada transformación en la bitácora.

**Visual:** tabla. No necesita imagen.

**Para exponer:** “Cada regla afecta solamente a los indicadores que dependen del campo problemático. Una unidad desconocida deja el volumen fuera del cálculo. Una interrupción de 90 minutos queda como desconocida para los límites de continuidad. Los extremos plausibles permanecen disponibles para revisión. La preparación también debe transformar las metas anuales a formato largo y conservar las vigencias del historial de sectores”.

**Fuente:** Diagnostico.pdf, página 4.

## Diapositiva 13. KPI de continuidad, volúmenes y energía

Punto 8 del diagnóstico, primera diapositiva.

**Texto para la diapositiva**

Agosto–diciembre de 2025

| KPI | Cálculo | Resultado |
|---|---|---|
| Continuidad ponderada | 100 × [1 − minutos-conexión interrumpidos / minutos-conexión evaluados] | 30 de 30 sectores bajo 99,5%, incluso en el mejor escenario |
| Diferencia de volúmenes | 100 × Σ(entrada − salida) / Σ entrada | 18,2% |
| Intensidad energética | Σ kWh / Σ m³ de entrada | 0,264 kWh/m³ |

Volúmenes e intensidad energética: 96.050 lecturas con volumen válido y unidades normalizadas.

**Visual:** tabla y, si el espacio lo permite, `T3_continuidad_limites.png` como visual principal acompañado de una versión abreviada del texto. Evitar reducir el gráfico hasta hacer ilegibles los sectores.

**Para exponer:** “La continuidad pondera los minutos por las conexiones vigentes en cada hora. La continuidad observada usa como denominador los minutos-conexión con interrupción válida. Los límites usan toda la exposición esperada y asignan 0 o 60 minutos de corte a las horas desconocidas. Los otros indicadores dividen sumas sobre la misma población válida. La diferencia global de 18,2% corresponde a agosto–diciembre, mientras que el 16,1% del análisis de sesgo corresponde al año completo”.

**Fuente:** Diagnostico.pdf, páginas 2–4.

## Diapositiva 14. KPI de costo, interrupciones y presión

Punto 8 del diagnóstico, segunda diapositiva.

**Texto para la diapositiva**

Agosto–diciembre de 2025

| KPI | Cálculo | Resultado |
|---|---|---|
| Costo de energía por m³ | Σ(kWh × tarifa) / Σ m³ de entrada | 37,61 CLP/m³ |
| Horas con interrupción | 100 × horas con minutos > 0 / horas con interrupción válida | 5,0%, sobre 99.150 horas |
| Horas con presión baja | 100 × horas con presión < 3,0 bar / horas con presión válida | 2,2%, sobre 99.500 horas |

Las seis métricas de calidad acompañan la interpretación de estos seis KPI.

**Visual:** tabla. No necesita un gráfico adicional. El costo utiliza las 96.050 lecturas con volumen válido y tarifa.

**Para exponer:** “El costo cubre solamente el período con tarifas. La frecuencia de interrupción y la de presión baja tienen denominadores diferentes. Estos porcentajes describen horas observadas, por lo que deben acompañarse de su cobertura. La presión menor a 3,0 bar funciona como señal operacional dentro del escenario docente”.

**Fuente:** Diagnostico.pdf, página 4.

## Diapositiva 15. Uso de IA y recomendación final

Punto 9 del diagnóstico.

**Texto para la diapositiva**

**Uso de IA declarado en la E1**

- Claude Code: T2, T5 y estructura.
- Codex: T1 y T3.
- OpenCode con Claude Haiku: T4.
- Verificación declarada: ejecución desde un kernel nuevo, contraste de cifras, hashes y revisión de figuras.

**Recomendación:** inspeccionar A-S20 y A-S25 comenzando por sus mediciones, y revisar la operación de A-S10.

Apoyo adicional de Codex en la redacción de este guion, con contraste documental de cifras y gráficos.

**Visual:** texto. Destacar la recomendación de cierre.

**Para exponer:** “El diagnóstico declara el uso de IA y las verificaciones realizadas por el equipo. En esta presentación también hubo apoyo de Codex para organizar el guion y contrastar el contenido con los documentos y las salidas guardadas. La recomendación prioriza tres inspecciones y precisa qué evidencia debe levantar cada una”.

**Fuente:** Diagnostico.pdf, página 4. La ejecución de los notebooks es una verificación declarada en la entrega original. Para este guion se revisaron documentos, tablas y figuras guardadas, sin volver a ejecutar el análisis.

## Archivos visuales para insertar

Carpeta de figuras:

`/Users/psychobb/Documents/Universidad/2-2026/Visualizacion/Visualizacion_Datos/Entrega_E1_AguasAndinas/E1/salidas/figuras/`

| Diapositiva | Archivo | Uso |
|---|---|---|
| 7 | T4_d_segmentos.png | Comparación de diferencias de volúmenes por sector |
| 8 | T2_atraso_carga.png | Comparación de atraso entre lotes |
| 8 | T4_costo_m3.png | Descomposición del aumento del costo |
| 13 | T3_continuidad_limites.png | Continuidad observada, límites y meta docente |

Apoyo opcional para preguntas: `T3_cobertura_interrupciones.png`, para mostrar dónde se concentran los faltantes. Todos los archivos anteriores existen en la carpeta de la entrega. Si se usa solo un panel, conservar o reponer su fuente, período, población y unidad.

## Fuentes de contenido

- Documento que se presenta: `/Users/psychobb/Documents/Universidad/2-2026/Visualizacion/Visualizacion_Datos/Entrega_E1_AguasAndinas/Diagnostico.pdf`, páginas 1–4.
- Contexto del caso: `/Users/psychobb/Documents/Universidad/2-2026/Visualizacion/Visualizacion_Datos/04_Aguas_Andinas_alumnos/00_Enunciado_general.docx`.
- Alcance académico de la E1: `/Users/psychobb/Documents/Universidad/2-2026/Visualizacion/Visualizacion_Datos/04_Aguas_Andinas_alumnos/entregas/Aguas_Andinas_E1_Diagnostico.docx`.

## Precisiones para la exposición

- Distinguir año completo de agosto–diciembre. El ranking y los seis valores KPI presentados corresponden a agosto–diciembre.
- La diferencia entre 110.160 horas esperadas y 100.000 filas recibidas es 10.160. Tras considerar la validez de fecha y sector, quedan 99.500 sector-horas observadas y 10.660 sin lectura válida. Son comparaciones diferentes.
- “Lectura válida” para cobertura identifica una hora y un sector válidos. La validez de volumen o interrupción requiere filtros adicionales. Por eso los denominadores de los KPI cambian.
- Conservar “diferencia de volúmenes” al describir el hallazgo. Una inspección debe distinguir problemas de medición de una pérdida real.
- El filtro de 80% es la decisión aplicada al ranking. El umbral de 95% propuesto en una ficha de calidad tiene otro propósito y no deja candidatos elegibles en agosto–diciembre.
- Los conteos de defectos no deben sumarse como si identificaran filas distintas, porque una misma fila puede presentar varios problemas.
- Los límites 0/60 describen escenarios extremos. No son intervalos de confianza.
- La verificación documental realizada para este guion no sustituye la reejecución del notebook.
