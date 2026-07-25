## 🛠️ Especificaciones del Sistema

Tu trabajo es construir ese sistema. Tiene dos partes principales que deben funcionar juntas de forma integrada:

1. **API REST (FastAPI):**
   * Gestiona los datos del inventario expuestos mediante endpoints para:
     * Listar productos.
     * Registrar nuevos productos.
     * Actualizar cantidades.
     * Obtener alertas de stock bajo.
   * **Persistencia:** Los datos se almacenan en un archivo `.csv` para mantener el estado entre sesiones.

2. **Agente de IA (Python):**
   * Se conecta a un LLM y utiliza la API de FastAPI como su conjunto de herramientas (*tools*).
   * **Bucle de Ejecución:** Recibe un mensaje de Carla, razona sobre la acción a tomar, ejecuta el endpoint correspondiente y responde con el resultado.
   * **Auditoría:** Cada paso del bucle queda registrado en `conversation_log.csv`.

---

## 🧠 Conocimiento Complementario: El Bucle del Agente y las Tools

A estas alturas del curso ya sabes construir una API con **FastAPI** y consumir servicios externos desde **Python**. Un agente de IA añade una capa de autonomía sobre esta arquitectura: **en lugar de que el desarrollador defina de forma rígida cuándo llamar a cada endpoint, es el LLM quien lo decide.**

Para lograrlo, defines tus endpoints como herramientas (*tools*) —cada una con un **nombre**, una **descripción clara** y sus **parámetros esperados**— y el modelo selecciona la opción adecuada basándose en el mensaje del usuario.

<Image src="image_agent_tag_7634482231248723870" alt="Diagrama del bucle de razonamiento del Agente: Pensar, Actuar, Observar y Repetir" caption="Bucle de Razonamiento del Agente" />

### Ciclo del Bucle de Razonamiento

<Sequence>
  <Step title="1. Observar" subtitle="Entrada de datos">
    Leer el input enviado por el usuario.
  </Step>
  <Step title="2. Pensar" subtitle="Inferencia con LLM">
    Enviar el contexto al LLM junto con las definiciones de las *tools* disponibles.
  </Step>
  <Step title="3. Actuar" subtitle="Ejecución de acción">
    Llamar a la *tool* (endpoint de la API) que el LLM seleccionó.
  </Step>
  <Step title="4. Actualizar" subtitle="Inyección de resultado">
    Inyectar el resultado obtenido de vuelta dentro del contexto del LLM.
  </Step>
</Sequence>

> 🔄 **Repetición:** El ciclo se repite iterativamente hasta que el LLM determina que tiene la información suficiente para generar una respuesta final.

### Requisitos del Agente (`agent.py`)
* Todo el ciclo del bucle debe implementarse en un **único archivo Python** denominado `agent.py`.
* Debe mantener el **historial completo de mensajes en memoria** durante la sesión para que el LLM pueda razonar basándose en intercambios anteriores.

---

## 📝 Registro de Conversación (`conversation_log.csv`)

Cada evento del bucle debe añadirse secuencialmente al archivo `conversation_log.csv` utilizando la siguiente estructura de campos:

| Campo | Descripción |
| :--- | :--- |
| `actor` | Entidad que genera el evento: `user`, `agent` o `tool`. |
| `message` | El contenido de texto o el resultado del evento. |
| `tool_call` | Nombre de la *tool* llamada (queda vacío si no aplica). |
| `timestamp` | Fecha y hora del evento en formato **ISO 8601**. |

> ⚠️ **Importante:** Este archivo es de tipo *append-only* (solo adición). Cada sesión añade filas al final del documento y **nunca debe sobrescribir** los registros anteriores.
# 💻 Qué debes hacer

## API (`api/app.py`)

- [ ] Crear una aplicación FastAPI que almacene los datos de inventario en un fichero `products.csv`
- [ ] `GET /inventory` — Devuelve la lista completa de productos
- [ ] `POST /inventory` — Añade un nuevo producto (`name`, `quantity`, `unit`)
- [ ] `PATCH /inventory/{product_id}` — Actualiza el stock de un producto existente (acepta un valor `delta`: positivo para entradas de stock, negativo para salidas)
- [ ] `GET /inventory/alerts` — Devuelve todos los productos cuya cantidad está por debajo de un umbral configurable (por defecto: 10 unidades)
- [ ] Todos los endpoints deben devolver códigos de estado HTTP apropiados y mensajes descriptivos en caso de error

## Agente (`agent.py`)

- [ ] Definir los endpoints de tu API como **tools** para el LLM — cada tool debe tener un `name`, una `description` y `parameters` tipados claramente
- [ ] Implementar el **bucle del agente** completo: Observar → Pensar → Actuar → Actualizar → Repetir
- [ ] El agente debe mantener el historial de conversación en memoria durante la sesión
- [ ] Cuando el LLM seleccione una tool, el agente debe llamar al endpoint de la API correspondiente e inyectar el resultado de vuelta en el contexto
- [ ] El bucle debe terminar de forma limpia cuando el LLM devuelva una respuesta final sin llamadas a tools pendientes
- [ ] El agente debe exponer una interfaz CLI sencilla: leer el input del usuario desde el terminal e imprimir la respuesta del agente

## Registro de conversación

- [ ] Cada evento (mensaje del usuario, respuesta del agente, llamada a tool, resultado de tool) debe añadirse al fichero `conversation_log.csv`
- [ ] El CSV debe incluir los cuatro campos requeridos: `actor`, `message`, `tool_call`, `timestamp`
- [ ] El fichero debe persistir entre sesiones (solo adición, nunca sobrescribir)

## General

- [ ] La API debe estar en ejecución antes de iniciar el agente. Documenta cómo arrancar ambos procesos en el README
- [ ] ⚠️ **IMPORTANTE:** No uses ningún framework de agentes (LangChain, LlamaIndex, AutoGen, etc.). El bucle del agente debe implementarse manualmente en Python puro

---

## ✅ Qué vamos a evaluar

- [ ] La FastAPI expone los cuatro endpoints requeridos y devuelve respuestas correctas
- [ ] Los productos persisten en `products.csv` y sobreviven un reinicio del servidor
- [ ] El bucle del agente implementa correctamente el ciclo Observar → Pensar → Actuar → Actualizar → Repetir
- [ ] Las tools están definidas con nombres, descripciones y parámetros tipados que el LLM puede utilizar de forma fiable
- [ ] El agente llama al endpoint de la API correcto cuando el LLM selecciona una tool
- [ ] El resultado del LLM se inyecta de vuelta en el historial de conversación antes de la siguiente iteración
- [ ] `conversation_log.csv` se crea y se popula con los cuatro campos en cada evento
- [ ] El registro es de solo adición en múltiples sesiones
- [ ] El agente gestiona al menos una interacción de varios pasos (por ejemplo, añadir un producto y preguntar inmediatamente por las alertas)
- [ ] No se usa ningún framework de agentes — el bucle está codificado a mano en Python

> **Nota:** El diseño de interfaz y la presentación visual no se evalúan. Una interfaz de terminal es suficiente.