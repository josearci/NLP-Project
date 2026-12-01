# Consulta ciega de la muestra principal

La fuente es la exportación en inglés del 1 de octubre de 2026. Los 300 IDs proceden del archivo claims_300.csv de la muestra principal. La adquisición recorre todos los fragmentos oficiales por lotes y escribe una base de consulta independiente por fragmento. La revisión extraída y el texto comprimido se conservan junto con el título y el identificador de página. Esta caché sirve exclusivamente para buscar evidencia durante la anotación. Sus resultados y las pistas históricas quedan fuera de los índices, insumos y predicciones de los modelos.

Desde la raíz del proyecto, ejecutar en terminales independientes:

```sh
python3 data/consulta_principal/adquirir.py --lectores 3
python3 data/consulta_principal/actualizar.py
```

Los archivos de progreso identifican los bytes procesados, número de páginas del espacio principal y errores o huellas verificadas por fragmento. Los archivos de bloqueo impiden que dos procesos de adquisición escriban la misma base. Al reanudar, se omiten los fragmentos terminados, y los incompletos se releen para verificar su huella completa. Las consultas de un lote nuevo aprovechan la caché ya creada y evitan una nueva descarga. Los fragmentos completos alcanzan estado verificado después del cotejo de longitud y SHA-256 oficial y del control de integridad de la base local. Las actualizaciones parciales indican explícitamente si aún falta la comprobación del fragmento.

Cada dos minutos se publica candidatos.jsonl con un registro por afirmación. También puede actualizarse una sola vez con `python3 data/consulta_principal/preparar.py`, cuando el actualizador continuo esté detenido. El generador combina frases extraídas del claim con títulos que figuran en la evidencia histórica disponible, sin usar ni exportar el veredicto histórico. Consulta títulos y variantes de desambiguación, sigue redirecciones y presenta hasta ocho artículos y cuatro pasajes por artículo. Las revisiones completas segmentadas con prosa-en-v1 se conservan bajo articulos/. Cada clave localiza una oración en una revisión concreta. Los títulos recuperados pueden tener homónimos o relación débil con la afirmación. Los revisores deben comprobar su pertinencia y la suficiencia del grupo elegido.

Las dos cifras de cobertura cuentan los claims con al menos una página y aquellos con al menos una página procedente de un fragmento verificado. Se puede iniciar la lectura con el resultado parcial. Antes de fijar un grupo de evidencia se comprueban la revisión y el SHA-256 del fragmento correspondiente. La ausencia de resultados en una consulta por títulos exige ampliar la búsqueda.
