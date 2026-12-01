# DeBERTa-v3-base para verificación histórica FEVER

Verificador de tres clases ajustado en inglés a partir de la revisión [8ccc9b6 de Microsoft](https://huggingface.co/microsoft/deberta-v3-base/tree/8ccc9b6f36199bec6961081d44eb72fb3f7353f3). El orden de las clases está registrado en config.json. La cabeza de clasificación se inicializó con semilla 42. Se entrenaron todos los parámetros con ejemplos históricos de FEVER y se seleccionó el checkpoint mediante macro-F1 en validación interna.

Se conservan pesos, tokenizador y aviso MIT del modelo base. Los fuentes y la licencia aplicable a los datos se describen en [la documentación del proyecto](../../docs/fuentes.md). La [receta y los resultados](../../artifacts/verificacion/README.md) delimitan el subconjunto, la construcción de evidencia y el alcance de la comparación.

Para inferencia con transformers, cargar este directorio mediante AutoModelForSequenceClassification.from_pretrained y AutoTokenizer.from_pretrained con use_fast=False. El primer texto es la afirmación. El segundo concatena cada título y su oración. Truncar el segundo texto a la longitud conjunta de 256 tokens y conservar los títulos, el orden y las claves de la evidencia seleccionada. Aplicar softmax a los logits y leer las etiquetas con model.config.id2label.
