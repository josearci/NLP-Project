# M3 con GloVe 6B

M3 utiliza los mismos 1.536 IDs históricos de entrenamiento que M4 original y su variante con orden balanceado. Cada clase aporta 512 ejemplos. Los 400 IDs de selección y los 1.600 IDs de reporte se mantienen comunes a los demás verificadores.

Usamos los vectores ingleses de 300 dimensiones de Wikipedia 2014 y Gigaword 5. Para cada entrada calculamos la media de los vectores conocidos de la afirmación y de la evidencia con sus títulos. Una entrada sin palabras conocidas recibe el vector cero. El vocabulario de búsqueda solo permite leer del archivo las filas necesarias para los ejemplos de esta ejecución. Los valores de GloVe se mantienen fijos en entrenamiento, selección y validación.

Una red con 128 unidades, activación ReLU y dropout de 0,2 recibe la concatenación de las dos medias, su diferencia absoluta y su producto por componente. Entrenamos con AdamW, tasa 0,001, lotes de 64 y semilla 42. Se eligió la época de mayor macro-F1 en los 400 ejemplos de selección. La paciencia de tres épocas y el límite de 20 se fijaron antes de la evaluación. Cada época baraja el orden de todas las clases.

Para reproducir la corrida, descargar glove.6B.zip de Stanford y ejecutar desde la raíz:

```sh
curl -fL https://downloads.cs.stanford.edu/nlp/data/glove.6B.zip -o glove.6B.zip
python src/verificacion/glove.py glove.6B.zip
```

El entrenamiento requiere las particiones, los pares históricos y la lista de IDs del primer ajuste M4. El modelo restaurado utiliza el mismo tokenizador por expresión regular y el miembro glove.6B.300d.txt del ZIP. Las métricas incluyen cobertura efectiva de tokens, SHA-256 del archivo fuente y del clasificador y el historial de selección. Stanford publica los vectores bajo PDDL 1.0. [Fuente y licencia](https://nlp.stanford.edu/projects/glove/)

La ejecución local eligió la época 1. En los 1.600 casos de reporte, el macro-F1 fue de 0,378 con contexto de referencia y 0,345 con contexto recuperado. El vocabulario cubrió el 98,8 % de los tokens de afirmaciones de entrenamiento y el 99,6 % de los tokens de evidencia. La red, con sus pesos restaurados, está en [models/M3](../../../models/M3/README.md).
