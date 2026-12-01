# Tamaño de la muestra y sensibilidad del FEVER score adaptado

La comparación principal usa el acierto o fallo de ambos sistemas en cada afirmación. La discordancia es la proporción de afirmaciones en que exactamente uno acierta. Aplicamos la función `sensibilidad` del [notebook de protocolo](../../notebooks/02_protocolo.ipynb) con un contraste exacto bilateral de McNemar, alfa 0,05 y potencia 80 %. La función promedia sobre el número de pares discordantes bajo cada escenario. La unidad de análisis es la afirmación independiente. Si hay familias de afirmaciones muy correlacionadas, estos cálculos pueden sobrestimar la precisión.

## Diferencia mínima detectable en puntos porcentuales

| Total válido | Calibración | Evaluación | Discordancia 10 % | Discordancia 20 % | Discordancia 30 % | Fracción válida requerida de la reserva original |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 600 | 200 | 400 | 4,56 | 6,44 | 7,86 | 100 % |
| 450 | 150 | 300 | 5,30 | 7,42 | 9,09 | 75 % |
| 300 | 100 | 200 | 6,40 | 9,12 | 11,12 | 50 % |
| 150 | 50 | 100 | 8,84 | 12,77 | 15,85 | 25 % |
| 90 | 30 | 60 | Inalcanzable | 16,21 | 20,05 | 15 % |

La última columna supone que se parte de los 200 y 400 IDs ya reservados y exige cumplir la fracción **por separado en cada partición**. Por ejemplo, para reunir 150 y 300 observaciones válidas se necesitan al menos 150/200 de calibración y 300/400 de evaluación. Si se seleccionan inicialmente solo 450 IDs, cualquier exclusión reduce la potencia de esa fila. El escenario inalcanzable indica que ni siquiera una diferencia de 10 puntos, la máxima posible con 10 % de discordancia, alcanza 80 % de potencia con 60 pares.

## Cobertura necesaria para una diferencia de interés

Como referencia para decidir el presupuesto, consideramos una mejora de **10 puntos porcentuales**. Es un escenario de planificación que el equipo puede sustituir por otro antes de evaluar. Buscamos el menor n entero cuya diferencia detectable queda por debajo de ese valor con la misma función.

| Discordancia prevista | Mínimo de pares finales válidos | Fracción de los 400 IDs finales |
| ---: | ---: | ---: |
| 10 % | 78 | 19,50 % |
| 20 % | 168 | 42,00 % |
| 30 % | 249 | 62,25 % |

La fracción válida mide la proporción de claims que pueden adjudicarse conforme a la guía. La cobertura de páginas o de grupos de evidencia por el recuperador es otra cantidad. Una afirmación con veredicto adjudicado sigue en el denominador cuando ambos sistemas fallan al recuperar la evidencia.

## Regla para elegir y congelar el alcance

1. Fijar antes de evaluar la diferencia de interés y un escenario de discordancia, usando la calibración o una hipótesis declarada. Con 10 puntos y discordancias de 10–30 %, la opción de 450 es la menor de la tabla que alcanza el objetivo en los tres escenarios, siempre que conserve al menos 249 pares finales válidos.
2. Medir en un piloto independiente y con el corpus acordado el tiempo de revisión inicial de Astra, la fracción consultada con Claude Opus 5.5 (llamado Sol en los registros), el costo de esas consultas y la proporción adjudicable por estrato. Estimar horas como N × (minutos de revisión inicial + fracción consultada × minutos adicionales por consulta) / 60. Un candidato hallado por título en un prefijo del volcado no permite estimar la tasa de adjudicación del corpus completo.
3. Escoger el mayor tamaño viable con estos tiempos y la disponibilidad hasta la fecha interna. Dentro de las particiones reservadas tomar por estrato de etiqueta histórica prefijos de un orden seudoaleatorio fijado con semilla. Congelar los IDs y la asignación antes de consultar predicciones. Conservar una fila por ID, incluso cuando quede sin resolver. Evitar reposiciones individuales motivadas por dificultad, por falta de una página o por resultado del modelo.
4. Declarar la muestra inicial, el número adjudicado y los motivos de exclusión por partición y estrato. Recalcular la sensibilidad con el tamaño válido real. Si el trabajo solo permite 60–100 casos finales, interpretar el resultado como exploratorio para efectos moderados.
