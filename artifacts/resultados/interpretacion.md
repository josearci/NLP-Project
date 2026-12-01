# Casos de evaluación y alcance de las métricas

La comparación estricta se calcula sobre 167 de los 200 casos reservados. Se excluyeron 33 antes de puntuar por ambigüedad o insuficiencia de la investigación disponible. Entre los 167 hay 140 casos verificables para las métricas de recuperación y 27 NEI. El [desglose](diagnostico_final.json) contiene el ID, la etiqueta predicha y la presencia de un grupo para cada fallo.

| Tipo | ID | Observación |
| --- | ---: | --- |
| Recuperación | 455 | El moderno respaldó correctamente la participación de Sheryl Lee en una comedia dramática romántica. El grupo adjudicado vinculaba a Lee con Café Society y establecía el género de la película. Las cinco oraciones entregadas carecían del grupo completo. |
| Verificación | 204356 | El moderno recuperó el grupo de referencia que clasifica el Cretácico como período. Aun así, respaldó la afirmación de que es un evento. |
| Cambio de etiqueta | 5137 | La afirmación sobre el uso del griego en la radio pasó de NEI histórico a SUPPORTS. La revisión adjudicada documenta los boletines de ERA 5 en griego. La transición acredita disponibilidad de evidencia en la revisión consultada y admite también diferencias de búsqueda y anotación. |

El [diagnóstico con evidencia adjudicada](oraculo/metricas.json) comparte idénticos contextos entre los modelos y conserva los 27 NEI con contexto recuperado. Sus resultados miden clasificación. La [comparación principal](metricas_finales.json) exige también recuperar el grupo completo. Los límites de cobertura, cambio temporal y generalización quedan descritos en [el análisis del informe](../../paper/sections/analisis_final.tex).
