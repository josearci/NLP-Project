# Protocolo experimental de FEVER en inglés

Versión 1, 21 de noviembre de 2026. Este documento fija el diseño antes de acceder a los resultados de evaluación. La disponibilidad y la versión exacta de cada fuente se registran en T02. Las mediciones se incorporarán cuando se ejecuten los experimentos.

| Pregunta | Comparación | Resultado que se informa |
|---|---|---|
| P1. ¿Cuánto cambia la verificación al modernizar el sistema? | Clásico con selección TF-IDF y M2 frente a recuperación con títulos, reranker BGE y M4, sobre los mismos claims y corpus actualizado | Diferencia moderno menos clásico en FEVER adaptado, intervalo del 95 % y costo |
| P2. ¿Qué predice el texto de la afirmación por sí solo? | M0 mayoritaria/aleatoria, M1 solo claim y M2/M4 con evidencia sobre la misma partición | Exactitud, macro-F1, matriz de confusión y errores asociados a negación y números |
| P3. ¿Qué cambia entre Wikipedia 2017 y el volcado actualizado? | Mismos IDs y pesos, con evidencia y anotaciones propias de cada versión | Transiciones de etiqueta, disponibilidad de evidencia y puntuación en cada versión sobre el subconjunto común |
| P4. ¿Dónde se pierde evidencia o se equivoca el verificador? | R1 TF-IDF, R2 BM25 y R3 BM25 con títulos. Sobre candidatos idénticos cruzar selector léxico/BGE con verificador M2/M4. Comparar M2, M3 GloVe y M4 también bajo evidencia anotada | Recall de páginas a 5, 10, 20 y 50, MAP y MRR, precisión/recall de oraciones a 5, grupos completos y brecha frente al oráculo |

## Particiones

Usar semilla 42 en muestreo, modelos y remuestreo, fijar los generadores de Python, NumPy y PyTorch que correspondan y registrar sus versiones. En el entrenamiento histórico, separar aproximadamente 90/10 por componentes de claims conectados mediante páginas de evidencia. Asignar NEI de forma estratificada. Comprobar duplicados de texto e IDs y registrar solapamientos residuales de páginas entre particiones. Ajustar vocabularios, rasgos y modelos con el entrenamiento.

Del desarrollo público, seleccionar sin reemplazo por etiqueta histórica y sin consultar predicciones. Ordenar registros por ID antes de aplicar la permutación con NumPy PCG64(42) dentro de cada etiqueta, en orden SUPPORTS, REFUTES, NOT ENOUGH INFO. Tomar respectivamente 67/67/66 para calibración y los siguientes 133/133/134 para evaluación. Generar el manifiesto una vez, después de retirar duplicados con entrenamiento o entre splits, y conservar los IDs y la huella SHA-256. El piloto de anotación utiliza ejemplos diferentes. Informar las proporciones observadas tras la reanotación.

## Contrato de intercambio

Guardar JSON Lines en UTF-8. Los identificadores relacionados se conservan como campos, sin concatenar títulos ni interpretar guiones bajos. Cada corrida declara un único snapshot. Los nombres de archivo quedan a cargo de cada ficha.

| Registro | Campos y reglas |
|---|---|
| Claim | `claim_id` entero original de FEVER, `claim` texto original, `split` en train, validation, calibration o evaluation |
| Oración | `sentence_key`, `title`, `text`. La clave del volcado actualizado es la lista [snapshot_id, page_id, revision_id, sentence_id], con tres enteros y numeración desde cero tras la segmentación versionada. La histórica es [snapshot_id, título_FEVER, null, número_original]. |
| Anotación adjudicada | `claim_id`, `snapshot_id`, `status` (resolved o unresolved), `label`, `evidence_groups`. Cada grupo contiene claves de oración que en conjunto bastan para el veredicto. Los grupos externos son alternativas. NEI usa la etiqueta literal NOT ENOUGH INFO y grupos vacíos. Un caso sin resolver lleva label=null y motivo documentado. |
| Candidatos | `claim_id`, `snapshot_id`, `run_id`, `candidates` en orden descendente de relevancia, con `sentence_key` y `score`. Para empates, ordenar por clave dentro del mismo snapshot. |
| Predicción | `claim_id`, `snapshot_id`, `run_id`, `predicted_label`, `predicted_evidence` con hasta cinco claves distintas en orden, `probabilities` como mapa de las tres etiquetas literales a probabilidades que suman uno para modelos probabilísticos. |
| Corrida | `run_id`, versiones del código, entorno, fuentes, pesos y tokenizador, hashes de corpus, partición, gold y configuración, semilla, etapas activas, hiperparámetros, hardware y tiempo. Vincular las predicciones por run_id. |

Las etiquetas verificables son SUPPORTS y REFUTES. Para adaptar el evaluador histórico, codificar cada página actualizada mediante la serialización JSON compacta de [snapshot_id,page_id,revision_id] y conservar sentence_id como segundo elemento del par. Para 2017 usar directamente título FEVER y número original. Verificar que todas las referencias se resuelven contra el mismo corpus.

## Congelación y puntuación

1. Seleccionar el corpus completo o una muestra de páginas independiente de las afirmaciones según el piloto T04. Congelar la regla, el manifiesto y la segmentación antes de evaluar. La anotación sigue el protocolo T08, con revisión primaria de Astra, consulta selectiva a Claude Opus 5.5 (llamado Sol en los registros) y adjudicación de Astra según la decisión del equipo del 21 de noviembre. Excluir únicamente casos sin resolver según esa guía antes de ver las predicciones. Informar totales seleccionados, adjudicados y excluidos con motivo.
2. Elegir el recuperador clásico R1–R3 y sus parámetros en calibración por FEVER adaptado del sistema clásico. En empate preferir el menor tiempo de consulta medido en el mismo hardware. Fijar allí también el límite de candidatos, inclusión de títulos y truncamiento. Seleccionar el checkpoint de DeBERTa con validación histórica. Registrar todos los valores efectivos y las huellas de datos/configuración antes de abrir la reserva final.
3. Calcular un indicador por claim. Para SUPPORTS y REFUTES se exige etiqueta correcta y al menos un grupo completo dentro de las cinco primeras oraciones distintas. Para NOT ENOUGH INFO basta la etiqueta correcta. Los fallos de recuperación y predicciones ausentes cuentan como errores. Los diagnósticos de recuperación usan claims verificables con evidencia anotada. Para el oráculo de clasificación en NEI usar contextos recuperados comparables y documentar la política para evitar que una entrada vacía revele la etiqueta.
4. Medir sobre todos los IDs adjudicados de evaluación en una sola tanda con las configuraciones fijadas. Informar la diferencia media de indicadores emparejados en puntos porcentuales y percentiles 2,5 y 97,5 de 1.000 remuestreos con reemplazo de los mismos pares. Reportar el tamaño efectivo, los dos sentidos de discordancia y las estimaciones de sensibilidad de T08. Interpretar la comparación temporal teniendo en cuenta el cambio simultáneo de corpus y anotaciones.
