# Fuentes y condiciones de reutilización

Consulta del 21 de noviembre de 2026. El proyecto evalúa afirmaciones en inglés sobre dos versiones fijas de Wikipedia.

## Corpus y adquisición

| Recurso | Versión y comprobación | Condiciones para la entrega |
| --- | --- | --- |
| Wikipedia actualizada | Exportación completa de contenido actual, enwiki, 2026-10-01, XML con compresión bzip2. Se recuperó el [manifiesto oficial](https://dumps.wikimedia.org/other/mediawiki_content_current/enwiki/2026-10-01/xml/bzip2/SHA256SUMS). La [copia local](enwiki-2026-10-01.SHA256SUMS) contiene 19 entradas. Su SHA-256 es `2c464c05b8b3e4d9f1c14b951c0f29b4f96643d67b8dd8a9227b982fda9c57fa`. | Para el texto ordinario, aplicar CC BY-SA 4.0. Conservar URL de la página y revisión, historial de atribución, avisos específicos y enlace a la licencia. Identificar extracción y segmentación como modificaciones. Los materiales incorporados pueden tener condiciones adicionales. Véanse los [términos de Wikimedia, §7](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use#7._Licensing_of_Content). |
| FEVER 1.0 | El proyecto FEVER distingue entrenamiento, desarrollo etiquetado de la tarea compartida y Wikipedia procesada de junio de 2017. Usar [train.jsonl](https://fever.ai/download/fever/train.jsonl), [shared_task_dev.jsonl](https://fever.ai/download/fever/shared_task_dev.jsonl) y [wiki-pages.zip](https://fever.ai/download/fever/wiki-pages.zip). T05 registra tamaños y hashes de los ficheros efectivamente descargados. [Catálogo oficial](https://fever.ai/dataset/fever.html) | Las anotaciones incorporan texto de Wikipedia. Se aplican los términos de las páginas de origen o, si esos términos están indisponibles, CC BY-SA 3.0. Conservar el aviso, atribución y procedencia con los derivados. [Licencia de FEVER](https://fever.ai/download/fever/license.html) |

Para verificar los fragmentos de 2026, descargar cada nombre del manifiesto desde su directorio original. Desde el directorio con los 19 ficheros, ejecutar `shasum -a 256 -c /ruta/al/manifiesto` sustituyendo la ruta por la copia proporcionada. El manifiesto documenta la integridad esperada. La extracción y el conteo de páginas corresponden a T05. Para cada oración distribuida registrar la revisión que permite reconstruir su procedencia, por ejemplo con `https://en.wikipedia.org/w/index.php?oldid=REVISION_ID`.

## Modelos y vectores

| Recurso | Revisión y uso previsto | Distribución |
| --- | --- | --- |
| BAAI/bge-reranker-v2-m3 | Cross-encoder sobre pares de afirmación y oración con título. Revisión `953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e`. [Repositorio del publicador](https://huggingface.co/BAAI/bge-reranker-v2-m3/tree/953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e) | Apache 2.0. Si se redistribuyen los pesos o adaptaciones, adjuntar licencia, conservar atribuciones/avisos aplicables y documentar cambios. |
| microsoft/deberta-v3-base | Base para el ajuste supervisado del verificador. Revisión `8ccc9b6f36199bec6961081d44eb72fb3f7353f3`. [Repositorio de Microsoft](https://huggingface.co/microsoft/deberta-v3-base/tree/8ccc9b6f36199bec6961081d44eb72fb3f7353f3) | MIT. Adjuntar aviso de copyright y texto de licencia al distribuir pesos adaptados e identificar datos y receta de ajuste. |
| GloVe 6B | Wikipedia 2014 + Gigaword 5, miembro de 300 dimensiones de glove.6B.zip para M3. [Descargas de Stanford](https://nlp.stanford.edu/projects/glove/) | Los vectores están bajo PDDL 1.0. Stanford distribuye el código por separado bajo Apache 2.0. Registrar el hash de los vectores utilizados. |

## Qué respalda la literatura

La [bibliografía](../paper/references.bib) incorpora los metadatos de ACL Anthology, los registros de los editores y los manuscritos de los autores. Para la revisión del equipo:

| Trabajo | Qué decisión respalda |
| --- | --- |
| Thorne et al., FEVER y FEVER Shared Task (2018) | El primero define las tres etiquetas y las anotaciones. El segundo fija la evaluación conjunta de veredicto y grupos de evidencia. Un score con oro de 2026 debe identificarse como adaptado. |
| Chen et al. (2017), DrQA | Recuperación inicial de páginas mediante coincidencia léxica. El índice TF-IDF local es una implementación inspirada en DrQA. |
| Nie et al. (2019), Yoneda et al. (2018), Hanselowski et al. (2018) | Motivan respectivamente la coincidencia con títulos, el ranking con rasgos léxicos y el uso de entidades. Conviene comparar su aporte con el mismo presupuesto de candidatos. |
| Soleimani et al. (2020) | Separan la selección de evidencia de la inferencia. Su resultado publicado de Recall@5 corresponde a documentos FEVER en su protocolo. [Artículo](https://arxiv.org/abs/1910.02655) |
| Schuster et al. (2019) | Las pistas léxicas justifican el control con solo la afirmación. Informar la calidad de clasificación de este control por separado. |
| Guo et al. (2022) | Ubican recuperación y predicción dentro de la verificación automática. Delimitan el alcance de la investigación. |
| Manning et al. (2008), Robertson y Zaragoza (2009), Pennington et al. (2014) | Fundamentos de TF-IDF, BM25 y la ablación GloVe. |
| He et al. (2023) | Fundamentan el preentrenamiento de DeBERTa-v3. El desempeño como verificador depende del ajuste con FEVER. [Artículo](https://arxiv.org/abs/2111.09543) |
| Chen et al. (2024) y BAAI (2024) | El artículo M3-Embedding documenta el codificador base. La documentación de BAAI identifica el checkpoint derivado como reranker y especifica su inferencia conjunta sobre cada par. [Artículo del codificador](https://aclanthology.org/2024.findings-acl.137/) · [Implementación de los autores](https://github.com/FlagOpen/FlagEmbedding/tree/master/examples/inference/reranker) |

**Alcance de la referencia del reranker.** La ficha de BAAI remite a M3-Embedding y a Li et al. sobre recuperación densa. En esas referencias y la documentación examinada no identificamos un artículo dedicado al entrenamiento y evaluación del checkpoint exacto bge-reranker-v2-m3. Para el artículo final, citar conjuntamente el trabajo técnico sobre su base, el checkpoint específico y el antecedente de Soleimani para ranking de evidencia. Señalar este límite al responder al monitor. La documentación de la familia menciona entrenamiento con datos FEVER y, en ese apartado, describe variantes basadas en LLM. La composición exacta del entrenamiento de esta revisión necesita evidencia específica antes de atribuírsela. [Ficha de BAAI](https://huggingface.co/BAAI/bge-reranker-v2-m3) · [Segundo trabajo citado por BAAI](https://arxiv.org/abs/2312.15503)
