# Verificación de afirmaciones FEVER con Wikipedia actualizada

Proyecto final de ISIS 4221 Procesamiento de Lenguaje Natural, Universidad de los Andes.

**Integrantes:** Ivan David Suarez Ruiz, Diego Rodríguez Baquero y Jose Arciniegas Polanco.

## De qué se trata

Tomamos afirmaciones del dataset FEVER, por ejemplo *"Fiji's largest island is Kauai"*, y un sistema busca en Wikipedia oraciones que la apoyen (SUPPORTS), la contradigan (REFUTES) o concluye que no hay información suficiente (NOT ENOUGH INFO). FEVER se construyó con la Wikipedia de 2017; nosotros usamos la exportación en inglés del **1 de octubre de 2026**.

Comparamos dos sistemas sobre las mismas afirmaciones y el mismo índice:

- **Clásico:** BM25 con títulos, selección léxica de oraciones y regresión logística (M2).
- **Moderno:** el mismo recuperador, el reranker BGE-reranker-v2-m3 y DeBERTa-v3-base ajustado (M4).

Usamos 300 afirmaciones: 100 de calibración (para elegir el sistema clásico) y 200 de evaluación, que se evaluaron una sola vez.

**Resultado principal:** sobre 167 casos adjudicados de evaluación, el clásico acertó 7 (4,19 %) y el moderno 22 (13,17 %). La diferencia es de 8,98 puntos (IC del 95 %: 4,79 a 13,77). Los otros 33 casos se excluyeron porque eran ambiguos o no se pudo resolver su evidencia; cada uno tiene su motivo registrado. Casi toda la mejora está en la clase NOT ENOUGH INFO, y solo 6 de 140 afirmaciones verificables tenían su evidencia dentro del índice. Los detalles están en el artículo.

**Análisis exploratorio (R4), posterior a la congelación:** para medir cuánto pesa la cobertura del índice, R4 busca por título en el volcado completo (19.304.708 páginas) y deja igual el resto del sistema y los verificadores. Con R4, el moderno pasa de 22 a 72 aciertos sobre los mismos 167 casos (43,11 %; diferencia de 29,94 puntos, IC del 95 %: 20,96 a 38,32) y el clásico de 7 a 37. No reemplaza la comparación principal. [Resultados, límites y reproducción](artifacts/exploratorio/titulos/README.md)

## Entregables

| Qué | Dónde |
| --- | --- |
| Artículo (PDF) | `deliverables/articulo.pdf` |
| Fuente LaTeX para Overleaf | `deliverables/fuente.zip` |
| Diapositivas | `deliverables/diapositivas.pdf` |
| Video | **[ENLACE DE YOUTUBE PENDIENTE]** |
| Datos, pesos y predicciones | [datos.zip](https://github.com/suarezivan/NLP-Project/releases/download/entrega-final/datos.zip) |

## Estructura de carpetas

| Carpeta | Contenido |
| --- | --- |
| `notebooks/` | Los cinco notebooks, ya ejecutados con sus salidas |
| `src/` | Código de recuperación, verificación y evaluación |
| `src/exploratorio/`, `artifacts/exploratorio/titulos/` | Código, predicciones y métricas del análisis exploratorio R4 |
| `data/raw/fever`, `data/processed/fever` | Datos originales de FEVER, particiones y caracterización |
| `data/anotaciones`, `data/gold` | Selección de afirmaciones, revisiones y anotaciones finales (calibración y evaluación) |
| `data/indice_piloto`, `data/consulta_principal` | Scripts para construir el índice y la caché de consulta del volcado |
| `models/` | Pesos entrenados (controles, M2, M3 y M4) con tokenizador y licencia |
| `artifacts/` | Candidatos, predicciones de cada sistema, métricas y mediciones de tiempo |
| `manifests/`, `docs/` | Fuentes, hashes, particiones, protocolo y licencias |
| `paper/`, `presentation/` | Fuente del artículo y de la presentación |
| `deliverables/` | PDFs finales y scripts para descargar recursos grandes y armar el ZIP |

Algunas de estas carpetas (por ejemplo `data/raw`, `models` y las predicciones) vienen dentro de `datos.zip`.

## Hardware y tiempos

Todo se corrió en un **Mac M4 Pro con 48 GiB de memoria unificada** (macOS, Python 3.12). Los modelos neuronales usaron la GPU del Mac (Metal/MPS); la evaluación corre en CPU. No usamos nube. La única excepción es el análisis exploratorio R4, que se corrió en un equipo con una GPU NVIDIA RTX 3080 Ti.

| Paso | Tiempo aproximado |
| --- | --- |
| Evaluar las predicciones guardadas (reproduce los resultados del artículo) | Segundos |
| Recuperación léxica de las 300 afirmaciones (TF-IDF / BM25 / BM25 + títulos) | 8,5 s / 26,7 s / 27,2 s |
| Reranking con BGE (31.198 pares) | 6 min |
| Ajuste e inferencia de DeBERTa (corrida de 1.536 ejemplos) | 3,5 min |
| R4 (exploratorio): índice completo por título / recuperación de las 300 / BGE de dos conjuntos de candidatos | 17 min / 17,5 s / 157 s |

No hace falta volver a entrenar: los pesos están en `datos.zip`.

## Instalación

1. Descargar `datos.zip` (enlace en la tabla de entregables) y descomprimirlo en la raíz del proyecto (la carpeta donde está este README) **sin reemplazar los archivos que ya existen**. El zip incluye una copia de algunos archivos del repo, y los del repo son la versión final:

```sh
unzip -n datos.zip
```
2. Crear el entorno e instalar dependencias:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

3. Comprobar que SQLite tiene FTS5 (lo usa BM25) y que el evaluador funciona:

```sh
python -c 'import sqlite3; sqlite3.connect(":memory:").execute("create virtual table prueba using fts5(texto)")'
python -m unittest discover -s src/evaluacion -p 'test_*.py'
```

## Reproducir los resultados del artículo

Con las predicciones y anotaciones de `datos.zip`, estos dos comandos reproducen las métricas finales. El primero comprueba la selección del sistema clásico hecha con calibración; el segundo evalúa sobre la reserva:

```sh
python src/evaluacion/evaluar_reserva.py congelar data/gold/calibration.jsonl artifacts/resultados/freeze.json
python src/evaluacion/evaluar_reserva.py evaluar data/gold/evaluation.jsonl artifacts/resultados/freeze.json artifacts/resultados/metricas_finales.json
```

## Orden de los notebooks

| Orden | Notebook | Qué hace |
| --- | --- | --- |
| 1 | `01_datos.ipynb` | Carga FEVER, busca duplicados y arma las particiones |
| 2 | `02_protocolo.ipynb` | Calcula qué diferencia se puede detectar según el tamaño de la muestra |
| 3 | `03_recuperacion.ipynb` | Recuperadores R1, R2, R3 y reranking con BGE |
| 4 | `04_verificacion.ipynb` | Controles sin evidencia, M2, M3 y DeBERTa |
| 5 | `05_evaluacion.ipynb` | Resultados finales, control 2017, diagnóstico, calibración y análisis exploratorio R4 |

Los notebooks ya están ejecutados. Para volver a correrlos hay que construir primero el índice y descargar BGE:

```sh
python data/indice_piloto/descargar.py      # descarga 352 MiB de prefijos del volcado
python data/indice_piloto/construir.py      # el índice ocupa unos 962 MiB
python src/recuperacion/tfidf.py
python src/recuperacion/lote.py data/anotaciones/principal/claims_300.csv principal300 R1_limpio R2 R3
python deliverables/recursos.py bge
python src/recuperacion/bge.py models/base/bge R2 R3 --claims data/anotaciones/principal/claims_300.csv --lote-datos principal300
```

Y luego ejecutarlos en orden:

```sh
python -m ipykernel install --prefix .venv --name fever-proyecto
jupyter nbconvert --execute --to notebook --ExecutePreprocessor.kernel_name=fever-proyecto --ExecutePreprocessor.timeout=-1 --output-dir=cuadernos_ejecutados notebooks/0*.ipynb
```

Ojo: correr los notebooks sobrescribe archivos en `artifacts/` y `manifests/`. Si quieren comparar con los resultados originales, háganlo en una copia del proyecto.

Todo lo aleatorio usa la **semilla 42**.

## Pasos opcionales (reconstrucción completa)

Estos pasos solo hacen falta para regenerar desde cero lo que ya viene en `datos.zip`.

**Repetir la inferencia de todos los verificadores** (requiere los vectores GloVe):

```sh
python deliverables/recursos.py glove
python src/verificacion/inferencia_ciega.py
```

**Volver a entrenar DeBERTa y regenerar los pares históricos** (requiere la Wikipedia de 2017 y el modelo base):

```sh
python deliverables/recursos.py historico
python src/verificacion/pares.py
python deliverables/recursos.py deberta
python src/verificacion/deberta.py models/base/deberta
python src/verificacion/diagnosticar_m4.py models/base/deberta
```

**Regenerar el control de 2017:** `python src/verificacion/control_2017.py`, después de descargar el archivo histórico.

**Repetir la consulta usada para anotar** (descarga y verifica los 46.611.684.453 bytes comprimidos del volcado):

```sh
python data/consulta_principal/adquirir.py --lectores 3
python data/consulta_principal/preparar.py
```

Para guardar por separado los 19 XML originales con sus hashes: `python deliverables/recursos.py enwiki`. Para regenerar el wikitext de las revisiones citadas: `python deliverables/extraer_revisiones.py`.

**Repetir el análisis exploratorio R4** (requiere unos 80 GB libres; `datos.zip` ya trae los candidatos de R3, los pesos de M2 y M4, las anotaciones y los resultados de R4, y solo hay que descargar el volcado y BGE; los detalles están en `artifacts/exploratorio/titulos/README.md`):

```sh
python deliverables/recursos.py enwiki     # 19 archivos, 46,6 GB, con SHA-256 verificado
python deliverables/recursos.py bge
python src/exploratorio/indice_completo.py data/raw/enwiki indice_completo.sqlite
python src/exploratorio/titulos.py indice_completo.sqlite models/base/bge
```

**Volver a armar el paquete:** `python deliverables/empaquetar.py`. El archivo `manifests/contenido_zip.json` registra el SHA-256 de cada archivo del ZIP.

## Datos y licencias

| Fuente | Licencia |
| --- | --- |
| [FEVER 1.0](https://fever.ai/dataset/fever.html): `train.jsonl`, `shared_task_dev.jsonl`, `wiki-pages.zip` | Términos de las páginas de Wikipedia de origen o, si no están disponibles, CC BY-SA 3.0 |
| Wikipedia en inglés, exportación del 2026-10-01 (`mediawiki_content_current`) | CC BY-SA 4.0 para el texto. Cada oración citada conserva su revisión; la atribución está en `https://en.wikipedia.org/w/index.php?oldid=REVISION_ID` |
| BAAI/bge-reranker-v2-m3 | Apache 2.0 |
| microsoft/deberta-v3-base | MIT |

Las anotaciones de 2026 que generamos están en `data/gold`, junto con los datos originales y los scripts que las produjeron. Detalle completo de fuentes, versiones y condiciones en [docs/fuentes.md](docs/fuentes.md).
