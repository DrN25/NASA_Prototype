# Space Biology — README

Este repositorio contiene el prototipo del proyecto centrado en el paquete `src`.

La documentación completa y detallada del código está en:

- `src/PROJECT_DOCUMENTATION.md` (documentación en español, fuente de verdad para el paquete `src`).

Resumen rápido

- El paquete `src` implementa: ingest, extracción, embeddings, indexación (FAISS), construcción de grafo y un servidor (FastAPI) que sirve una UI 3D estática.
- El frontend está en `src/web/static/index.html` y consulta la API implementada en `src/web/api.py`.

Comandos esenciales (desde la raíz del repo)

1. Activar entorno y dependencias (PowerShell):

```powershell
& .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2. Ejecutar pipeline (ingest → extract → embed → index):

```powershell
python -m src.cli process --limit 0
```

3. Construir el grafo a partir del índice:

```powershell
python -m src.graph.builder
```

4. Ejecutar servidor (API + UI estática):

```powershell
uvicorn src.web.api:app --reload
```

5. Abrir la UI en el navegador: `http://127.0.0.1:8000/`

Notas breves

- La documentación técnica y el mapa de archivos del paquete `src` se encuentran en `src/PROJECT_DOCUMENTATION.md`.
- El frontend limita por defecto el número de nodos mostrados (configurable en `src/web/static/index.html`) para preservar rendimiento del navegador.

¿Quieres que agregue instrucciones Docker, un `requirements.txt` explícito o controles UI para ajustar el número de nodos desde la interfaz? Dime cuál y lo implemento.
