![Cabecera](assets/cabecera_agentes.png)

# Agente de investigación del TFM — LangGraph + RAG

Agente multiagente construido con LangGraph que ayuda a consultar la
bibliografía de un Trabajo de Fin de Máster sobre **categorización
basada en esquemas, IA y física teórica** (memorias auto-asociativas,
modelos generativos, paisajes de energía aplicados a cognición). Usa un
**RAG completo** como tool, más una API académica externa, una tool
auxiliar determinista y una tool multimodal, con una pausa de
**Human-in-the-Loop (HITL)** antes de cerrar cada respuesta.

## Encaje en el proyecto incremental

| Pieza | Proyecto | Rol |
|-------|----------|-----|
| 1 | [Project Break RAG](https://github.com/nimart2002/RAG-basics) | Sistema RAG modular y usable |
| **2** | **Este repo — Agente · LangGraph** | Ese mismo RAG, usado como **tool** del agente |
| 3 | Proyecto final MLOps | Empaquetar, desplegar y monitorizar |

**El RAG viene de PB1, reutilizado tal cual** (mismo corpus, mismo
pipeline de indexado y retrieval) — no se ha construido un RAG nuevo
para este proyecto. Vive ahora en el paquete `rag/` de este repo.

## Tema y corpus

- **Fuentes** (idénticas a PB1, PDF + Markdown):
  - Kingma, D. P. y Welling, M. (2014). *Auto-Encoding Variational Bayes*. (`data/Kingma(2022).pdf`)
  - Parga, N. et al. (2023). *Emergent computations in trained artificial neural networks and real brains*. (`data/Parga(2022).pdf`)
  - Spens, E. y Burgess, N. (2024). *A generative model of memory construction and consolidation*. (`data/Spens(2023).pdf`)
  - Glosario de conceptos propio (`data/glosario_conceptos.md`)
- Materiales públicos/de acceso institucional, uso educativo.

## Instalación

```bash
python -m venv .venv
source .venv/bin/activate   # Windows (PowerShell): .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cp .env.example .env        # rellenar GEMINI_API_KEY
```

> En Windows, si `pip install`/`streamlit run` fallan por una política
> de "Control de aplicaciones", usa siempre `python -m pip ...` /
> `python -m streamlit ...` en vez del ejecutable directo.

## Indexar el RAG (offline)

Reconstruye el índice vectorial en `output/chroma_db/` (gitignored,
regenerable en cualquier momento):

```bash
python -m rag.cli --index
```

## Probar el RAG de forma aislada (sin el agente)

Útil para confirmar indexado + pregunta in-corpus + abstención, igual
que en PB1, pero ya desde este repo:

```bash
python -m rag.cli --ask "¿Qué es un esquema?"
```

## CLI del agente

```bash
python main.py --demo "¿Qué es un esquema (schema)?"   # modo demo: un pedido, auto-aprobado
python main.py                                          # modo interactivo: tú apruebas/rechazas cada respuesta
```

En modo interactivo, cada pedido muestra el log del grafo (qué
especialistas y tools se usaron), la respuesta propuesta y su plan en
viñetas, y pregunta `¿Aprobar esta respuesta? (s/n):` antes de cerrarla.
Rechazar no corta la sesión: se puede seguir escribiendo pedidos nuevos.
Escribe `salir` para terminar.

## Interfaz Streamlit

```bash
python -m streamlit run app.py
```

Chat con historial, botones **✅ Aprobar** / **❌ Rechazar** cuando hay
una respuesta pendiente de HITL, un expander de **debug** con el log
del grafo por mensaje, y un botón **Nueva conversación** que genera un
`thread_id` nuevo (aislado del anterior).

## Multimodal

La tool `describir_imagen` usa por defecto `assets/imagen_demo.png` —
una figura de `Spens(2023).pdf` (*Generative network vs. Autoassociative
network*). Pregúntale algo como *"¿Qué muestra el diagrama de la figura
sobre memoria autoasociativa?"* para activarla.

## Estructura del proyecto

```text
.
├── config.py              # hiperparámetros centralizados (RAG + agente)
├── main.py                # CLI del agente: --demo / interactivo con HITL
├── app.py                 # Streamlit del agente
├── src/
│   ├── state.py           # EstadoAgente (TypedDict del grafo)
│   ├── llm.py              # cliente LLM compartido (supervisor/especialistas/sintetizar)
│   ├── graph.py            # grafo multiagente + HITL (LangGraph)
│   ├── agent.py            # procesar_turno / aprobar_plan / run_demo
│   └── tools/
│       ├── __init__.py     # allowlist + ejecutar_tool
│       ├── rag_ask.py          # tool → RAG completo (RAG_responder)
│       ├── api_semantic_scholar.py  # API externa + fallback
│       ├── formatear_cita.py        # tool auxiliar determinista
│       └── describir_imagen.py      # tool multimodal
├── rag/                    # RAG completo de PB1 (load/chunk/embed/index/retrieve/generate)
│   └── cli.py              # CLI aislado del RAG (--index/--query/--ask)
├── data/                   # corpus RAG (3 PDFs + glosario)
├── assets/
│   └── imagen_demo.png     # demo multimodal
├── queries/
│   └── preguntas_eval.json # preguntas de evaluación heredadas de PB1
├── entregables/
│   └── informe_decisiones.md
└── referencia/             # notebooks de clase (apoyo, no entregable)
```

## Tools (allowlist)

| Tool | Tipo | Qué hace |
|---|---|---|
| `RAG_responder` | RAG completo | Pregunta anclada en la bibliografía del TFM; se abstiene si no hay evidencia |
| `API_semantic_scholar` | API externa | Busca papers relacionados; fallback local en JSON si falla la red |
| `formatear_cita` | Auxiliar determinista | Cita APA de una de las 4 fuentes del corpus, sin LLM ni red |
| `describir_imagen` | Multimodal | Describe `assets/imagen_demo.png` con Gemini Vision |

Solo se ejecutan tools dentro de `TOOLS_PERMITIDAS` (`config.py`) — ver
`src/tools/__init__.py`.

## Decisiones clave

- **2 especialistas** (`bibliografia`, `investigacion_externa`) cubren
  las 4 categorías de tools exigidas sin inflar el grafo.
- El **HITL** se sitúa después de `sintetizar`: se aprueba/rechaza la
  respuesta ya combinada, no notas parciales de un especialista.
- `MemorySaver` + `thread_id`: una conversación de CLI o de Streamlit =
  un hilo; "Nueva conversación" = thread_id nuevo.
- Reintento con espera creciente ante límites de cuota del tier
  gratuito, tanto en el RAG (`rag/embed.py`) como en las llamadas del
  agente (`src/llm.py`, `src/graph.py`).
- Los prompts de los especialistas instruyen explícitamente a **no
  inventar** contenido cuando una tool falla (ver fallo documentado en
  el informe).

## Capturas

*(añadir aquí: `--index`, `--demo` con varias tools en el log, chat de
Streamlit, HITL aprobando y rechazando)*

## Equipo

- Nicolás Martínez

## Nota sobre asistencia de IA

Se ha usado un asistente de IA como apoyo didáctico durante el
desarrollo (explicación de conceptos de LangGraph, depuración de
errores). El diseño, las decisiones y el código final son revisados y
ensamblados por el autor.