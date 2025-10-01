# Especificación avanzada — Space Biology Knowledge Graph (Prototipo)

Objetivo: definir todo lo necesario (herramientas, decisiones, pipeline, API, frontend, despliegue y pruebas) para implementar un prototipo avanzado que procese ~500 artículos de la NASA y los muestre en una visualización 3D interactiva con búsqueda semántica.

---

## Decisiones principales a confirmar

1. Ingesta de artículos
   - Opciones:
     - Descargar todos los artículos (batch) y guardarlos como archivos .txt (recomendado - reproducible y más rápido durante la demo).
     - Hacer scraping / download on-demand por URL (más flexible, riesgo de latencia y bloqueos).
     - Ambas: batch para el corpus principal + on-demand para añadir nuevas entradas.
   - Recomendación: batch inicial (descarga/curación) + endpoint de "ingesta nueva" para agregar artículos extra.

2. Formato de almacenamiento
   - Archivos planos: `data/articles/{id}.txt` + metadatos JSON `data/meta/{id}.json` (rápido y sencillo).
   - Base de datos documental (opcional): MongoDB/Postgres para búsquedas y metadatos.
   - Vector DB (obligatorio para búsqueda semántica a escala): FAISS (local), Milvus o Pinecone (hosted).
   - Recomendación: JSON+archivos para almacenamiento primario + FAISS local durante hackathon; opcionalmente Pinecone si hay clave y presupuesto.

3. Representación / embeddings
   - Opciones: OpenAI Embeddings, Cohere, or SentenceTransformers (local) (ej: all-MiniLM-L6-v2 o similar).
   - Recomendación: si tienes clave OpenAI/Cohere usa su embedding para calidad y rapidez; si quieres todo local, usa `sentence-transformers`.

4. Resúmenes y extracción
   - Resumen: LLM (OpenAI/gpt-family) o modelos de summarization (BART/PEGASUS) offline.
   - Metadata extraction (autor, fecha, referencias): heurísticas + NER (spaCy) o LLM prompts para estructuras inconsistentes.

5. Clustering y grafo
   - Clustering: HDBSCAN o KMeans (KMeans simple pero HDBSCAN flexible si clusters son irregulares).
   - Definición de links: top-k similitud por cosine (en embeddings) + enlaces de citación si se extraen referencias.

6. Frontend
   - Librería de grafo 3D: `3d-force-graph` (rápida, usa Three.js internamente) o implementación personalizada en Three.js/React-Three-Fiber para mayor control.
   - Framework UI: simple HTML/JS para demo o React (Create React App / Vite) si quieres UI avanzada (buscador, filtros, paneles).
   - Recomendación: Vite + React + react-three-fiber + zustand para estado (si hay tiempo), o `3d-force-graph` + vanilla JS para MVP rápido.

7. API / Backend
   - Framework: FastAPI (rápido y sencillo) — ya usado en prototipo.
   - Endpoints mínimos:
     - GET /graph -> nodos + links (precomputado JSON paginado o filtrable)
     - GET /doc/{id} -> detalle completo
     - POST /ingest -> agregar artículo (opcional)
     - GET /search?q= -> búsqueda semántica (recupera top-k por embedding)
   - Caching: Redis o simple cache en memoria para resultados repetidos (útil en demo).

8. Despliegue
   - Opciones: Render, Railway, Vercel (frontend estático) + Render/Railway para backend (y vector DB si usado).
   - Recomendación: Backend container en Render; FAISS local funciona durante demo en una VM; para demo pública Pinecone + Render si se dispone de claves.

9. Seguridad y gestión de claves
   - No guardar claves en repo. Usar variables de entorno (Render secrets, GitHub Actions secrets).

---

## Lista detallada de herramientas y librerías (MVP -> Avanzado)

MVP (hackathon rápido)
- Python + FastAPI
- scikit-learn (si TF-IDF / KMeans) o sentence-transformers (embeddings)
- FAISS (local) o usar cosine similarity en memoria si corpus pequeño
- 3d-force-graph (frontend)
- Uvicorn para servir

Mejoras (post-MVP)
- OpenAI / Cohere embeddings
- Pinecone / Milvus (vector DB gestionada)
- LLM para summaries (OpenAI / local Llama-like models)
- React + Vite + react-three-fiber para frontend
- Redis para cache

---

## Pipeline detallado (paso a paso)

1) Ingesta (batch)
   - Recolección:
     - Suministrar un CSV/JSON con list of URLs o un zip con artículos.
     - Script `ingest/download.py` que descarga HTML y extrae el texto principal (readability/newspaper3k or BeautifulSoup + heuristics).
   - Normalización:
     - limpiar HTML, eliminar scripts, normalizar whitespace, detectar idioma.
   - Guardar raw + text:
     - `data/raw/{id}.html` y `data/articles/{id}.txt` y `data/meta/{id}.json`.

2) Preprocesado
   - Tokenización básica y limpieza (lowercase, remove stopwords si TF-IDF).
   - Extraer metadata (título, autor, date) por heurística y NER.

3) Representación
   - Obtener embeddings por documento (prompt batching, 1 embedding por documento o por chunk si doc grande).
   - Guardar vectores en FAISS (o Pinecone).

4) Indexado y búsqueda
   - Construir índice FAISS y mapear id -> metadata.
   - Endpoint `/search` que: convierte query a embedding → busca top-k → devuelve resultados y snippets.

5) Clustering & grafo
   - Clustering por embeddings (HDBSCAN/KMeans) para labels de tópico.
   - Calcular similitud y crear links top-k.
   - Generar archivo JSON `graph.json` precomputado para frontend.

6) Frontend
   - Mostrar grafos 3D con nodos coloreados por cluster.
   - Panel derecho con metadata y resumen.
   - Búsqueda (barra) que llama `/search` y resalta nodos.
   - Filtrado por autor / fecha / tópico.

7) Experiencia dinámica
   - WebSockets o polling corto para actualizaciones si se ingesta nuevo contenido en vivo.
   - Lazy load de nodos (mostrar clusters resumidos y expandir al pedir).

---

## Endpoints propuestos (contrato)

- GET /graph
  - params: ?clusterId=&limit=&minWeight=
  - returns: { nodes: [{id,title,summary,keywords,cluster}], links: [{source,target,weight}] }

- GET /doc/{id}
  - returns: {id,title,full_text,summary,keywords,metadata}

- GET /search?q=&top_k=
  - returns: ranked list with scores and snippet

- POST /ingest
  - body: {url or text}
  - returns: {id,status}

---

## Tareas ejecutables (TODO) — orden sugerido

1. Preparación (0.5 día)
   - Confirmar: acceso a los artículos (zip o URLs). Confirmar si usar OpenAI (clave).
   - Crear repositorio / rama para la feature.

2. Ingesta y scraping (1 día)
   - Script de descarga y extractor de texto (newspaper3k / readability).
   - Guardar raw + text + meta.

3. Embeddings y almacenamiento (1 día)
   - Implementar extracción de embeddings (OpenAI o sentence-transformers).
   - Guardar vectores en FAISS local + metadata map.

4. Clustering y grafo (0.5 día)
   - Clustering HDBSCAN/KMeans.
   - Generar `graph.json` con nodos y links.

5. Backend (0.5 día)
   - Endpoints `/graph`, `/doc/{id}`, `/search`, `/ingest`.

6. Frontend (1 día)
   - UI con grafo 3D, panel detalle, buscador, filtros.

7. Pruebas y pulido (0.5 día)
   - Smoke tests locales, performance check (500 docs), optimizaciones LOD.

8. Despliegue (0.5 día)
   - Contenerizar (Dockerfile), deploy en Render/Heroku/Railway + variables de entorno.

Tiempo total estimado MVP: ~5 días (1-2 desarrolladores podría acelerarse).

---

## Preguntas para confirmar antes de implementar

1. ¿Tienes los artículos: un ZIP, un listado de URLs o prefieres que haga scraping desde la web pública? (necesito la fuente)
2. ¿Dispondremos de clave API para OpenAI / Cohere para embeddings y/o resúmenes? ¿O preferimos soluciones locales con `sentence-transformers` y modelos de summarization? 
3. ¿Prefieres una implementación rápida (no-React, `3d-force-graph`) o una app React con más UX (búsqueda, filtros) para la entrega final?
4. ¿Deseas vector DB gestionada (Pinecone) o local (FAISS)?

---

Si confirmas estas preguntas, creo el archivo `ADVANCED_SPEC.md` final (ya creado aquí), y después implemento el siguiente paso que elijas (por ejemplo: ingest batch de artículos + embeddings y endpoint `/search`).

## Plan de trabajo (sin tocar código existente)

Objetivo: acordar todas las decisiones y el flujo antes de comenzar cualquier cambio en el repo. Este plan describe las tareas que vamos a ejecutar, los artefactos que generará el equipo y las decisiones que deben confirmarse.

Fases (sin editar el código del prototipo actual):

- Fase 0 — Confirmaciones (esta fase la acordamos en el ADVANCED_SPEC antes de tocar código)
   - Confirmar fuente de los artículos (ZIP local vs CSV con URLs). Si es CSV con PMC IDs, confirmad si preferís descargar todos los PDFs o solo los HTMLs.
   - Confirmar si el equipo hará internamente la lógica de extracción (resúmenes, keywords) o se permite usar una API externa para resúmenes/cleanup.
   - Confirmar la estrategia de indexado (FAISS local o Pinecone cuando haya clave).

- Fase 1 — Descarga e inventario (no modificar código existente)
   - Generar carpeta `data/raw_pdfs/` y script de descarga (se añadirá al repo solo cuando estéis listos).
   - Ejecutar una prueba de descarga con los primeros N=50 PDFs y revisar resultados (textuales y metadatos).

- Fase 2 — Extracción de metadata y texto (el equipo implementa la lógica de extracción manualmente si lo prefieren)
   - Para cada PDF/HTML generar:
      - `data/meta/{id}.json` con metadatos base (title, authors, date, doi, url_original)
      - `data/articles/{id}.txt` con texto limpio.
   - Revisión manual de unas 20 muestras para ajustar heurísticas.

- Fase 3 — Representación e indexado (FAISS local)
   - El equipo crea embeddings (local con `sentence-transformers`) a partir de sus textos y sube el índice FAISS.
   - Generar `graph.json` (nodos+links) para el frontend; esto puede automatizarse después.

- Fase 4 — Pruebas de integración y despliegue de demo
   - Encadenar el backend para servir `/graph`, `/search` y `/doc/{id}` sobre los artefactos generados.
   - Preparar demo local y checklist para la presentación.

Nota: en todo momento los cambios al código se harán en una rama separada y solo después de confirmar Fase 0.

## ¿Dónde está la metadata: en la web (HTML) o en el PDF?

Respuesta práctica y recomendación:

- Lo ideal (rápido y fiable): consultar la página HTML en PMC o usar APIs (Europe PMC / NCBI E-utilities) para obtener metadata estructurada. Estas páginas habitualmente contienen `title`, `authors`, `affiliations`, `publication date`, `doi`, `abstract` y enlaces de descarga al PDF.

- Qué ofrece cada fuente:
   - HTML (página PMC): suele tener metadata estructurada y un enlace claro al PDF. Es la mejor fuente para obtener metadatos sin probar extracción desde PDF.
   - PDF: contiene todo el contenido del artículo y, a menudo, la metadata en la portada (título, autores, afiliaciones). Sin embargo, extraer metadatos del PDF es más frágil (formatos variados, columnas, encabezados no estructurados). PDF es imprescindible para obtener el texto completo si el HTML no contiene el texto completo o está truncado.

- Recomendación para vuestro flujo (hackathon y considerando que queréis hacer la lógica internamente):
   1. Usar la página HTML / Europe PMC API para poblar `data/meta/{id}.json` (rápido y limpio).
 2. Descargar el PDF y extraer `data/articles/{id}.txt` para el texto completo y la extracción de referencias si es necesario.
 3. Si el PDF es una imagen o la extracción falla, usar OCR solo para ese PDF (p. ej. `pytesseract`).

De este modo tenéis metadatos fiables desde la web/API y el texto completo desde el PDF; así podéis aplicar vuestras propias heurísticas/IA para generar los resúmenes y keywords que queréis construir internamente.

---

Si te parece bien esta estructura, actualizo el `ADVANCED_SPEC.md` con cualquier otro detalle que queráis añadir (por ejemplo: campos exactos que queréis en `meta/{id}.json`, formato de los `id`, o reglas de prioridad para el uso de HTML vs PDF). Cuando confirmes, pasaré a marcar la tarea de descarga como lista para implementar y prepararé el script que leerá el CSV remoto.
