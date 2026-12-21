# Nota de cotejo con la pauta oficial (para Byron y Sepu)

Autor: Bastián Brito · Fecha: 2026-12-20

Ya subí el Word oficial de la entrega integrada a:
`04_Aguas_Andinas_alumnos/entregas/Aguas_Andinas_E2_Entrega_Integrada.docx`

Dejo acá los tres puntos que quedaron abiertos en `DISENO.md` y `HANDOFF_SEPU.md` al no estar el Word en el repo, sin tocar tus archivos (`DISENO.md`, `tablero_diseno.ipynb`, `grafico_deficiente.py`, `app_v1.py`, `app.py`) para no generar conflictos mientras armas la V2.

---

## 1. Políticas A y B confirmadas

Confirmado el acuerdo con José en `INTEGRACION.md`:
- **Política A (conservadora):** tras retirar copias exactas (`R04`), excluye cualquier fila que falle alguna regla `R01–R12` (incluidas anomalías de primera carga `R03` y alertas de magnitud/balance `R12`), además de la condición propia del KPI.
- **Política B (por indicador):** exige esquema, identificación, sector-hora único sin cuarentena y únicamente los campos/relaciones válidos de cada KPI; conserva mediciones operacionales si solo falla la primera carga (`R03`), mantiene exceso de capacidad (`R12`) como alerta y excluye `volumen_salida > volumen_entrada` solo del balance (`KPI-02`).
- **Tablero:** se mantiene **B como política por defecto** y **A como contraste**, tal como ya lo dejaste configurado.

---

## 2. Las tres preguntas textuales de la Matriz de Munzner (página 6 del Word)

En `DISENO.md` y `HANDOFF_SEPU.md` (§7) dejaste anotado cotejar las tres preguntas con la página 6 del Word. El texto literal de la pauta es:

1. **¿Qué sectores combinan menor continuidad y mayor exposición interrumpida?**
2. **¿Cuánto cambia la interpretación al incorporar horas desconocidas?**
3. **¿Dónde coinciden mayor intensidad energética y mayor diferencia de volúmenes?**

*(Para cada una la guía pide indicar en "qué": datos, tipos y granularidad; en "por qué": tarea del usuario; en "cómo": gráfico, marcas, canales y filtros, además de justificar al menos dos decisiones de codificación).*

Las vistas que implementaste ya responden estas tres preguntas, así que solo haría falta alinear la redacción de la tabla de Munzner en `DISENO.md` y `tablero_diseno.ipynb` cuando pases a V2.

---

## 3. Detalle del gráfico deficiente vs. corregido (página 6 del Word)

El párrafo literal de la página 6 dice:

> *"Además, produzcan en Python un gráfico deficiente y su corrección con los mismos datos. Rotulen el primero como incorrecto para fines docentes. Usar el microcaso de la prueba Hora ausente: mostrar 100% de continuidad sin advertencias y corregir la presentación agregando cobertura y límites de las horas desconocidas."*

En `grafico_deficiente.py` ya tienes `datos_microcaso()` (2 horas de igual peso, 1 observada sin corte y 1 ausente → cobertura 50 %, continuidad observada 100 %, límites 50 % a 100 %) dibujado como recuadro en el corregido, mientras que el par principal muestra `A-S27` el `2025-12-13` pintando ausentes con `fillna(0)` (promedio aparente 51,0 %). Cuando prepares la V2, revisa si conviene que el gráfico rotulado como `DEFICIENTE` muestre directamente ese microcaso declarando **100 % de continuidad sin advertencias** (o dejar ambos errores: el 100 % engañoso por omitir la hora ausente y el 51,0 % engañoso por rellenarla con cero).
