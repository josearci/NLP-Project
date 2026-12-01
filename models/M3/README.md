# M3 · Verificador con vectores GloVe

El archivo clasificador.pt guarda la red feed-forward de 1.200 entradas, 128 unidades ocultas y tres salidas, junto con el orden de las etiquetas y la dimensión de los vectores por token. Emplea el archivo original de Stanford glove.6B.300d.txt, disponible en data/raw/glove/glove.6B.zip dentro de este espacio de trabajo. El SHA-256 del ZIP es 617afb2fe6cbd085c235baf7a465b96f4112bd7f7ccb2b2cbd649fed9cbcf2fb.

Para procesar una nueva colección de afirmaciones, tokenizar tanto las afirmaciones como los títulos y oraciones del contexto con la función tokens en src/verificacion/glove.py. Pasar la unión de esos términos a cargar_vectores, construir las entradas con representar y restaurar state_dict sobre la red creada por red(). Activar eval() para inferencia, aplicar softmax a los tres logits e interpretar las salidas en el orden almacenado en etiquetas. [Receta y evaluación](../../artifacts/verificacion/M3/README.md)
