# Informe de decisiones — Agente multiagente (PB2)

## 1. Diseño del grafo

**Temática:** se mantiene la del PB1 — bibliografía del TFM (categorización
basada en esquemas, IA, física teórica). El RAG se reutiliza tal cual
(módulo `rag/`), expuesto al agente como la tool `RAG_responder`.

```text
START → supervisor ──┬── bibliografia ─────────┐
                     └── investigacion_externa ┼──► supervisor → …
                                                │
                          (cuando ya hay bastante) → sintetizar
                                                │
                              FINISH → aplicar (interrupt_before) → END
```

Se eligieron **2 especialistas** (mínimo exigido), repartiendo las 4
categorías de tools entre ellos de forma que cada uno tenga una
responsabilidad clara:

| Especialista | Responsabilidad | Tools |
|---|---|---|
| `bibliografia` | Preguntas ancladas en el corpus (texto) y figuras de los papers (imagen) | `RAG_responder`, `describir_imagen` |
| `investigacion_externa` | Contexto académico externo y citas formales | `API_semantic_scholar`, `formatear_cita` |

El **momento HITL** se colocó en `aplicar`, al final del todo (tras
`sintetizar`), porque lo que se aprueba o rechaza es la **respuesta
completa ya combinada**, no las notas parciales de un especialista — no
tendría sentido pedir aprobación de un fragmento a medias. `MemorySaver`
+ `thread_id` dan persistencia por conversación; `MAX_ITER=6` evita que
el supervisor entre en bucle si el LLM no converge.

## 2. Tools

| Tool | Tipo | Qué hace | Conexión con el RAG |
|---|---|---|---|
| `RAG_responder` | RAG completo | Envuelve `rag/generate.py::responder()` del PB1 (retrieval + umbral + generación anclada + abstención) | Es el RAG de PB1 sin cambios de lógica, solo un wrapper que reduce el `dict` de salida a un `string` (texto + fuentes) |
| `API_semantic_scholar` | API externa | Busca papers relacionados con un tema, con fallback local en JSON si falla la red | — |
| `formatear_cita` | Auxiliar determinista | Genera una cita APA a partir de los metadatos estáticos de una de las 4 fuentes del corpus | Usa los mismos nombres de fichero que devuelve `fuentes_desde_chunks()` del RAG |
| `describir_imagen` | Multimodal | Describe una imagen (`assets/imagen_demo.png`) usando Gemini Vision | — |

Las 4 están registradas en `src/tools/__init__.py` (`TOOL_REGISTRY` +
`ejecutar_tool`), que comprueba la **allowlist** (`TOOLS_PERMITIDAS` en
`config.py`) antes de ejecutar nada. Probado explícitamente: pedir una
tool no permitida (`ejecutar_tool("borrar_disco", {})`) devuelve
`[BLOQUEADO]` sin ejecutar código.

## 3. HITL — una aprobación y un rechazo

Misma pregunta, misma conversación (mismo `thread_id`), en dos turnos
consecutivos: primero rechazada, luego aprobada.

**Rechazo** (pregunta: *"¿Qué es un esquema?"*):

> Un esquema se define como un modelo interno estructurado y una
> estructura mental organizada que permite representar, categorizar e
> interpretar información nueva mediante experiencias previas. [...]
>
> Plan: "Son estructuras mentales que organizan la información..." /
> "Funcionan como modelos probabilísticos que permiten inferir datos y
> detectar irregularidades."

Al responder `n` en el prompt `¿Aprobar esta respuesta? (s/n):`, el
resultado fue: **"Respuesta rechazada. No se guarda como nota
validada."** — no se escribió nada en `output/notas_investigacion.jsonl`.

**Aprobación** (misma pregunta, turno siguiente en la misma sesión):

> Un esquema se define como un modelo interno que captura regularidades,
> funcionando como un conjunto de reglas para reconstruir y predecir
> información incompleta. [...]

Al responder `s`: **"Respuesta APROBADA y guardada"**, con el registro
añadido a `output/notas_investigacion.jsonl`.

**Observación:** rechazar no bloquea la conversación — se pudo seguir
escribiendo pedidos nuevos en el mismo hilo sin reiniciar el proceso,
justo lo que pide el criterio de aceptación de la Parte 3.

## 4. Multimodal

**Imagen:** `assets/imagen_demo.png` — la figura *Generative network vs.
Autoassociative network* de `Spens(2023).pdf` (la misma que en PB1
habíamos documentado como "ruido de extracción" al leerla como texto).

**Pregunta:** *"¿Qué muestra el diagrama de la figura sobre memoria
autoasociativa?"*

**Respuesta real de la tool:**

> El diagrama ilustra un sistema de aprendizaje complementario donde la
> red autoasociativa, situada en el hipocampo, actúa como maestro para
> entrenar a la red generativa de la neocorteza. Este mecanismo recupera
> patrones completos a partir de entradas ruidosas o parciales,
> minimizando la diferencia entre la información distorsionada y el
> patrón original.

Es una lectura real de la imagen (nota matices que no estaban en la
pregunta, como el rol del hipocampo frente a la neocorteza), no una
respuesta genérica — contrasta con el fallo documentado abajo, de
cuando esta misma tool fallaba por no existir el archivo.

## 5. Fallos conocidos

Documentamos 4 en vez de 3 porque los cuatro surgieron durante el
desarrollo real y cada uno enseña algo distinto.

1. **Un especialista puede inventar contenido si su única tool falla.**
   Antes de crear `assets/imagen_demo.png`, `describir_imagen` devolvía
   `[SIN IMAGEN] No se encontró el fichero...`, pero el especialista
   `bibliografia` igualmente generó una descripción plausible del
   diagrama basada solo en conocimiento general del modelo — justo lo
   que el enunciado prohíbe ("inventar datos que deberían venir de
   tools"). Se corrigió añadiendo una instrucción explícita en el
   system prompt de cada especialista: si una tool devuelve un error
   (`[SIN...]`/`[ERROR...]`), las notas deben decirlo explícitamente, no
   compensarlo inventando.

2. **Incompatibilidad de versión del SDK en los embeddings.** Al
   instalar las dependencias nuevas del agente (`langgraph`,
   `langchain-google-genai`), `pip` actualizó `google-genai` a una
   versión donde `embedding.values` devuelve un nivel de anidación
   extra. Esto rompía tanto el RAG "puro" (`rag/cli.py --ask`) como la
   tool `RAG_responder`, con el error de ChromaDB `Expected embeddings
   to be a list of floats or ints... got [[[...`. Se corrigió
   aplanando ese nivel extra en `rag/embed.py` si aparece, de forma
   compatible con ambas versiones del SDK.

3. **Formato de contenido estructurado en modelos Gemini "thinking".**
   `ChatGoogleGenerativeAI` devuelve `.content` como una lista de
   bloques (`[{"type": "text", "text": ..., "extras": {"signature":
   ...}}]`) en vez de un string plano con los modelos más recientes.
   La respuesta final del agente mostraba literalmente esa estructura
   como texto (`[{'type': 'text', ...}]`) en vez del texto real. Se
   corrigió en `src/llm.py::invocar()` extrayendo el texto de cada
   bloque en vez de hacer `str()` del objeto entero.

4. **El límite de cuota del tier gratuito interrumpe el agente sin
   reintento.** A diferencia de `rag/embed.py` (que sí reintenta con
   espera), las llamadas del supervisor/especialistas no tenían ese
   mecanismo: un `429 RESOURCE_EXHAUSTED` tiraba el proceso entero a
   mitad de una sesión interactiva. Se corrigió añadiendo el mismo
   patrón de reintento con espera creciente (`20s * intento`, hasta 5
   intentos) tanto en `invocar()` como en la llamada de
   `generate_content` dentro de `_ejecutar_especialista`.

### Siguientes pasos (MLOps)

- **Fijar versiones exactas** en `requirements.txt` (`==` en vez de sin
  versión) para que una actualización de dependencias no vuelva a
  romper el formato de datos en producción (fallos 2 y 3).
- **Tests de humo end-to-end** en CI: un pedido real por cada
  especialista + un HITL aprobado + uno rechazado, antes de fusionar a
  `main`.
- **Monitorización de cuota y trazas de tools** (en vez de solo
  `print`), para detectar en producción cuándo se está cerca del
  límite de la API antes de que falle.
- **`SqliteSaver`** en vez de `MemorySaver` para no perder las
  conversaciones pausadas en HITL si el proceso se reinicia.