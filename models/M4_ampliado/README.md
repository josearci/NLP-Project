# M4_ampliado

Ajuste de DeBERTa-v3-base sobre 4,608 pares históricos FEVER con las clases intercaladas por ternas, lotes de 8 y AdamW con tasa 0,00001. Los pesos y el tokenizador se cargan desde esta carpeta con `AutoModelForSequenceClassification.from_pretrained` y `AutoTokenizer.from_pretrained`. La etiqueta de cada índice figura en `config.json`.

La [ficha del experimento](../../artifacts/verificacion/M4_revision/README.md) documenta la selección del checkpoint. Los [metadatos de la corrida](../../artifacts/verificacion/M4_revision/M4_ampliado.json) incluyen los identificadores de entrenamiento y el desempeño de selección.
