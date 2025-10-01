# Documentación del proyecto (solo `src`)

Este documento describe únicamente el código y los artefactos que pertenecen al paquete `src` del proyecto. No se mencionan ni describen carpetas fuera de `src` (p. ej. `data/`, `logs/` u otras rutas de salida). Cuando sea necesario aludir a archivos de salida generados por el código, se hace referencia de forma genérica y la ubicación concreta se configura desde `src/config.py`.

## Objetivo

Explicar de manera completa y práctica qué hace cada módulo dentro de `src`, cómo ejecutar las acciones desde el código de `src` y cómo entender las responsabilidades internas del sistema (ingesta, extracción, embeddings, indexación, servidor y frontend estático), sin listar ni documentar carpetas externas.

## Vista rápida de `src`

- `src/cli.py`
- `src/config.py`
- `src/clients/epmc.py`
- `src/ingest/` (descarga/normalización, código bajo `src`)
- `src/extract.py`
- `src/vector/` (embedding + indexer)
- `src/graph/builder.py`
- `src/web/api.py`
- `src/web/static/index.html`
- `src/PROJECT_DOCUMENTATION.md` (este archivo)

Cada entrada en esta lista corresponde a código fuente que forma parte del paquete `src` y cuya lógica está documentada en las secciones siguientes.

## Componentes y responsabilidades (solo `src`)

### `src/ingest` (`src/ingest/downloader.py` y utilitarios)
- Función principal: leer una lista de identificadores (desde un recurso interno bajo `src`, por ejemplo `src/resources`) y obtener metadata de Europe PMC.
- Comportamiento clave: construye las consultas a Europe PMC, obtiene metadatos y la URL del PDF cuando está disponible, y delega a otros módulos para descargar y normalizar la metadata.
- Interfaz pública: `ingest_from_csv(csv_path=None, limit=None, workers=...)` (exportada desde `src/ingest/downloader.py`) — recibe parámetros desde `src/cli.py`.

Nota: la ubicación física donde se guardan los PDFs y los JSON generados se define por `src/config.py`. Este documento no asume ni documenta un path fijo fuera de `src`.

### `src/extract.py`
- Función principal: extraer texto a partir de un PDF dado usando PyMuPDF (`fitz`) y devolver/almacenar el texto procesado (API interna usada por `src/cli.py` y `src/graph/builder.py`).
- Interfaz típica: una función `extract_text_from_pdf(pdf_path, out_path)` u otra similar que el resto del código invoca.

### `src/vector/embed.py`
- Se encarga de cargar el modelo de embeddings (sentence-transformers, por ejemplo `all-MiniLM-L6-v2`) y exponer utilidades para convertir una lista de documentos ({id, text}) en vectores numéricos.
- Interfaz exportada: `load_and_embed(docs)` o una clase `EmbeddingModel` que contiene `.model.encode(...)`.

### `src/vector/indexer.py`
- Construcción de índices y consulta sobre vectores. Implementa la lógica con FAISS u otra librería vectorial.
- Interfaz:
  - `build_faiss_index(embeddings, ids, dim, out_dir)` — construye y escribe un índice (la ruta final está parametrizada por `src/config.py`).
  - `load_faiss_index(out_dir)` — carga un índice desde la ruta configurada y devuelve (index, ids).
  - `query_index(index, ids, embedding, k)` — consulta k vecinos más cercanos y devuelve pares (id, score).

### `src/graph/builder.py`
- Construye una representación de grafo (nodos y enlaces) a partir del índice vectorial y de los embeddings. Sus responsabilidades dentro de `src`:
  - Obtener la lista de ids desde el indexer (cargando el índice que el indexer haya creado)
  - Asegurar que cada id tenga texto (invocando funciones de `src/extract.py` cuando sea necesario)
  - Generar embeddings si falta alguno y ejecutar clustering (KMeans) para agrupar/colorear
  - Crear enlaces consultando vecinos en FAISS (k vecinos por nodo)
  - Exponer `build_graph(k=5, n_clusters=None, out_path=None)` que devuelve la ruta de salida configurada por `src` (sin asumir rutas externas explícitas)

### `src/web/api.py`
- FastAPI app que expone la funcionalidad del paquete `src`:
  - `GET /` sirve el frontend estático embebido en `src/web/static` (si el servidor está configurado para servirlo)
  - `GET /graph` devuelve el grafo construido por `src/graph/builder.py` (el código lee la salida que `src` produzca en la ruta configurada)
  - `GET /doc/{doc_id}` devuelve la metadata asociada a un id, leyendo desde la ubicación que `src` usa para almacenar metadata
  - `POST /search` acepta un payload con la consulta y parámetros de paginación y usa el EmbeddingModel y FAISS cargados desde los módulos en `src/vector` para devolver resultados semánticos
  - `GET /suggest/{doc_id}` genera sugerencias basadas en el embedding del documento solicitado y consulta FAISS para vecinos

Nota: la API encapsula la lógica y carga en memoria el índice y el modelo de embeddings para acelerar las peticiones. Las rutas y acceso se ejecutan usando únicamente módulos en `src`.

### `src/web/static/index.html` (frontend dentro de `src`)
- Implementación cliente (estática) basada en `3d-force-graph` y `three.js`.
- Lógica principal del frontend (resumida):
  - Realiza `POST /search` al backend (la API dentro de `src`) con la consulta del usuario
  - Recibe un resultado principal (center) y luego pide `GET /suggest/{center}?k=<MAX>` al backend para obtener vecinos
  - Renderiza localmente (en el navegador) un subgrafo con hasta `MAX_NODES` nodos para mantener el rendimiento
  - Contiene la función `layoutInRings(...)` y la lógica de rendering (meshes, lights, colores, highlights)

El archivo `index.html` forma parte del paquete `src` y todo su comportamiento se describe y se gestiona desde allí.

## Documentación ampliada (flujo, herramientas y detalles técnicos)

Esta sección amplía la información técnica sobre el flujo completo de datos, las bibliotecas concretas usadas y las decisiones de diseño que se aplicaron durante el desarrollo.

### Flujo de datos (end-to-end)
- 1) Origen: la lista inicial de artículos (IDs/PMCID) se consume desde un CSV o una fuente similar que ingesta `src/ingest`.
- 2) Ingesta: `src/ingest/downloader.py` consulta Europe PMC/NCBI para obtener metadatos y (cuando es posible) la URL del PDF. Implementa heurísticas para manejar respuestas que devuelven páginas HTML (viewer) en lugar de PDFs directos: cuando no hay enlace directo intenta parsear la página HTML para encontrar enlaces a PDF y sigue redirecciones.
- 3) Descarga y normalización: los PDFs y la metadata normalizada se guardan en las rutas configuradas por `src/config.py`. Se evita sobrescribir metadatos con JSON vacíos; existen utilidades de reparación para regenerar `raw_meta` cuando faltan o están corruptos.
- 4) Extracción: `src/extract.py` usa PyMuPDF (`fitz`) para extraer texto tokenizado/limpio desde cada PDF y producir un archivo de texto intermedio por documento.
- 5) Vectorización: `src/vector/embed.py` carga un modelo local de sentence-transformers y convierte cada texto/documento en un embedding numérico.
- 6) Indexación: `src/vector/indexer.py` construye un índice FAISS y persiste el índice y el mapeo id<->posición. Se utiliza un índice por defecto de tipo IndexFlatIP con normalización L2 para trabajar de forma práctica con similitud coseno.
- 7) Construcción del grafo: `src/graph/builder.py` consulta el índice FAISS para vecinos k-NN de cada documento, opcionalmente ejecuta clustering (KMeans) para colorear/etiquetar nodos y construye `graph.json` con nodos y enlaces listos para renderizar.
- 8) API y UI: `src/web/api.py` expone el grafo, metadata y búsquedas semánticas por POST `/search`. El frontend estático en `src/web/static/index.html` consume la API para renderizar un subgrafo interactivo usando three.js y 3d-force-graph.

### Herramientas y librerías principales
- Python 3.8+ (o la versión definida en el entorno virtual del proyecto)
- FastAPI / Uvicorn - servidor HTTP y endpoints REST
- sentence-transformers (huggingface) - modelo de embeddings (por defecto `all-MiniLM-L6-v2` en `src/vector/embed.py`)
- FAISS - búsqueda vectorial (IndexFlatIP usado por defecto + L2-normalize para similitud coseno)
- scikit-learn - `KMeans` para clustering y anotación de nodos
- PyMuPDF (`fitz`) - extracción de texto desde PDFs
- three.js y 3d-force-graph (frontend estático en `src/web/static/index.html`) - visualización 3D del grafo en el navegador
- utilidades: requests, tqdm, numpy, scipy (según `requirements.txt`)

### Diseño técnico y decisiones
- Elección de embeddings: el proyecto usa un modelo local de `sentence-transformers` por su equilibrio entre coste y calidad. Es fácil de cambiar en `src/vector/embed.py` si se desea un modelo mayor o una API externa (OpenAI, Cohere, etc.).
- Indexación FAISS: `IndexFlatIP` (inner product) junto con L2-normalization produce comportamientos equivalentes a similitud coseno y es muy simple de persistir/cargar en disco. Para volúmenes mayores o latencias menores puede considerarse HNSW o un índice IVF + PQ.
- Clustering: KMeans para obtención de `cluster` (label) por nodo; aporta color/agrupación en la visualización. El número de clusters puede ser configurado por `src/graph/builder.py` o pasado como argumento.
- Robustez de ingest: se añadieron heurísticas que (1) no sobrescriben metadatos con JSON vacíos, (2) inspeccionan HTML de viewer para localizar PDFs y (3) scripts de reparación para reconstruir metadata y volver a descargar PDFs faltantes.

### API (endpoints principales en `src/web/api.py`)
- GET / -> sirve el frontend estático (si el servidor está configurado para servir archivos estáticos desde `src/web/static`).
- GET /graph -> devuelve el `graph.json` que creó `src/graph/builder.py` (nodos + links + meta mínima para render).
- GET /doc/{doc_id} -> devuelve la metadata (raw_meta) del documento solicitado. El endpoint implementa tolerancia: si no hay raw_meta puede intentar devolver texto extraído (`data/articles/*.txt`) como fallback.
- POST /search -> recibe JSON con { "query": "texto", "k": 10 } y devuelve resultados semánticos usando el mismo EmbeddingModel y FAISS index cargados en memoria.
- GET /suggest/{doc_id} -> devuelve vecinos sugeridos (k vecinos) para el documento dado consultando el índice FAISS.
- GET /health -> chequeos básicos (modelo cargado / índice disponible).

Notas de implementación API:
- El servidor carga en memoria el modelo de embeddings y el índice FAISS al arranque para reducir latencia de consultas.
- Los endpoints están diseñados para manejar ausencias parciales de metadata: usan archivos de texto extraídos como fallback cuando es necesario.

### Frontend (resumen y comportamiento clave)
- Ubicación: `src/web/static/index.html` — cliente estático que no necesita servidor de assets externo si se usa el `uvicorn` con configuración por defecto.
- Tecnologías: three.js + 3d-force-graph, DOM/CSS minimal para controles (input de búsqueda, spinner, área de diagnóstico).
- Flujo UI:
  - Usuario escribe una consulta y ejecuta búsqueda -> `POST /search`.
  - El backend responde con un nodo "center" y/o resultados principales.
  - El frontend solicita `GET /suggest/{center}?k=<MAX>` para obtener vecinos y renderiza un subgrafo con hasta `MAX_NODES` nodos para mantener rendimiento.
- UX y tweaks aplicados recientemente:
  - Eliminación de duplicados en enlaces "Open article on PMC" y utilización del título limpio (no sólo ID) como etiqueta del nodo.
  - Limpieza/sanitización de títulos para remover sufijos (por ejemplo DOI repetidos) antes de mostrar en la UI.
  - Comportamiento inicial especial: cuando el grafo contiene un único nodo (p. ej. al cargar el demo con un solo artículo), ese nodo se presenta grande y centrado ocupando la mayor parte de la pantalla; cuando el grafo expande a múltiples nodos la cámara hace un `zoom-out` programático para mostrar la topología completa.
  - Indicador visual (spinner) junto al cuadro de búsqueda que aparece mientras se realiza la consulta y mientras se reconstruye/renderiza el subgrafo.
  - Click en un nodo centra la cámara en el nodo clicado (focus), mientras que las operaciones programáticas de centrado mantienen un `currentCenterId` estable para las animaciones de zoom controladas por el código.
  - Overlay de diagnóstico (`#debug`) que muestra contadores útiles (nodos, meshes, estado THREE) para depuración rápida desde el navegador.

### Utilidades y scripts de mantenimiento (bajo `src/tools` o scripts invocados desde `src`)
- `fix_missing_meta.py` - reconstruye metadatos faltantes a partir de las páginas de artículo y archivos auxiliares. Útil cuando la ingesta escribió JSON vacíos o incompletos.
- `download_missing_pdfs.py` - intenta localizar y descargar PDFs que no fueron obtenidos en la primera pasada (busca en el HTML de viewer y sigue redirecciones).
- `src/cli.py` - orquesta pasos principales (ingesta, extracción, embedding, indexación, construcción del grafo) y expone opciones como `--force` para forzar recomputación.

### Comandos y ejemplos de ejecución (dentro del paquete `src`)
Nota: estas instrucciones se ejecutan desde la raíz del proyecto usando el paquete `src` (tal como se describe en la sección superior de este documento).

PowerShell (ejemplos):

```powershell
# Activar entorno virtual y dependencias
& .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Ejecutar el pipeline completo (ingesta/extract/embed/index/graph)
python -m src.cli process --limit 0

# Forzar re-procesado (largo, recrea embeddings e índice si procede)
python -m src.cli process --limit 0 --force

# Ejecutar solo el constructor de grafo
python -m src.graph.builder

# Iniciar la API (modo desarrollo, sirve archivos estáticos de `src/web/static`)
uvicorn src.web.api:app --reload
```

### Validaciones y pruebas rápidas
- Verificar que el índice FAISS exista y pueda ser cargado: el constructor del grafo (`src/graph/builder.py`) fallará de forma explícita si no encuentra un índice válido en la ruta configurada.
- Probar `POST /search` con una consulta corta y revisar que la respuesta incluya un `center` y que `GET /suggest/{center}` devuelva vecinos.
- Abrir la UI en el navegador (http://127.0.0.1:8000/ por defecto) y comprobar que al realizar una búsqueda el spinner se activa y el subgrafo se renderiza.

### Troubleshooting (problemas comunes y soluciones)
- Black screen / no aparecen nodos:
  - Revisar consola del navegador (DevTools) para errores de JavaScript; mirar el overlay `#debug` en la esquina de la UI para valores resumidos (nodos, meshes, THREE availability).
  - Confirmar que `GET /graph` o `POST /search` devuelven JSON válidos (usar curl o requests desde Python para inspeccionar). Si `/graph` está vacío, reconstruir con `python -m src.graph.builder`.
- Click en nodo que no centra correctamente:
  - El frontend mantiene un `currentCenterId` para programmatic zooms; sin embargo la acción de click está diseñada para forzar foco en el nodo clicado. Si el comportamiento persiste, copiar aquí la salida del overlay `#debug` y los errores de consola para que se pueda ajustar la lógica `focusNode` en `index.html`.
- Metadatos faltantes (nodos muestran solo ID o link duplicado):
  - Ejecutar `python -m src.tools.fix_missing_meta` para regenerar raw_meta desde páginas y reconstruir los textos extraídos si es necesario.
- PDFs no descargados / viewer HTML en lugar de PDF:
  - Ejecutar `python -m src.tools.download_missing_pdfs` que usa heurísticas para encontrar enlaces PDF embebidos en las páginas de viewer y seguir redirecciones.
- Búsquedas semánticas que devuelven malos vecinos:
  - Verificar que los embeddings se generaron con el modelo esperado (ver `src/vector/embed.py`). Si cambias de modelo reindexa y vuelve a construir FAISS para coherencia.

### Calidad y pruebas (sugerencias)
- Añadir tests unitarios para `src/vector` (embedding, normalización) y `src/graph` (construcción de nodos y links) para garantizar que cambios en los modelos o en FAISS no rompan el formato de salida.
- Añadir un test de integración ligero que arranque un índice tiny (p. ej. 10 documentos), construya un grafo y valide que `GET /graph` y `POST /search` funcionan.

### Próximos pasos y mejoras posibles
- Soporte de índices ANN más avanzados (HNSW, IVF+PQ) para mejorar latencia en colecciones grandes.
- Opción para seleccionar modelo de embeddings desde `src/config.py` o mediante variable de entorno.
- Guardar embeddings persistentes por documento (archivo .npy o DB) para evitar reempujar embeddings en cada rebuild parcial.
- Mejorar la UI para permitir ajuste dinámico de `MAX_NODES`, `ringCount` y parámetros de fuerza del layout.

---

Si quieres, puedo también generar un `README.md` en la raíz del repo que resuma lo esencial para que alguien externo levante el proyecto rápidamente y apunte al archivo `src/PROJECT_DOCUMENTATION.md` para detalles. ¿Lo genero ahora?

## Cómo ejecutar usando solo `src` (resumen)

Las instrucciones de ejecución que siguen usan únicamente módulos y comandos que pertenecen al paquete `src`.

1) Activar entorno Python y dependencias (esto prepara el entorno para ejecutar `src`):

```powershell
& .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2) Desde `src` puede invocarse el pipeline y los componentes principales mediante los módulos de `src`, por ejemplo:

```powershell
# Ejecutar proceso principal definido en `src/cli.py`
python -m src.cli process --limit 0

# Ejecutar el constructor de grafo que reside en `src/graph/builder.py`
python -m src.graph.builder

# Iniciar la API (FastAPI) implementada en `src/web/api.py`
uvicorn src.web.api:app --reload
```

Observación: las rutas concretas de salida/entrada que el código de `src` utiliza (por ejemplo, dónde guarda metadatos, PDFs, índice FAISS o grafo) están parametrizadas por `src/config.py`. Este documento no referencia ni documenta rutas fuera del paquete `src`.

## Puntos importantes y troubleshooting centrado en `src`

- Errores de importación: si al ejecutar módulos de `src` faltan dependencias, instale los requisitos y verifique que el entorno virtual esté activado.
- Fallos al cargar el índice en `src/vector/indexer.py`: compruebe que la invocación de `build_faiss_index` desde `src/cli.py` o desde utilidades previas se haya ejecutado correctamente.
- `GET /suggest/{id}` puede fallar si el módulo de ingest/a extracción (invocado desde `src`) no proporcionó texto para ese id; el manejo de errores y fallback están implementados en `src/web/api.py` y en `src/graph/builder.py`.

## Siguientes pasos recomendados (dentro de `src`)

- Añadir controles en `src/web/static/index.html` para ajustar `MAX_NODES` y `ringCount` en tiempo de ejecución.
- Añadir tests unitarios para funciones en `src/vector` y `src/graph`.
- Extraer configuración sensible a `src/config.py` para permitir rutas personalizadas sin cambiar el código.

---

Si quieres que adapte este documento para generar además un `README.md` en la raíz que haga referencia explícita al paquete `src`, lo hago ahora.
