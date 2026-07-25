# Agente de Inventario con Bucle de Razonamiento (FastAPI + LLM)

Este proyecto implementa un sistema de inventario para una pequeña empresa que necesita consultar y actualizar stock usando lenguaje natural.

La solución tiene dos componentes principales:

1. Una API REST con FastAPI para gestionar productos.
2. Un agente en Python que usa un LLM y llama a la API como conjunto de herramientas (*tools*).

## Objetivo

Permitir que una persona del negocio pueda pedir cosas como:

- "Registra una entrega de vasos de cartón"
- "Apunta la venta de 6 paquetes de filtros"
- "¿Qué productos están por agotarse?"

Y que el sistema:

- Interprete la intención con IA.
- Ejecute la acción correcta en la API.
- Responda con un resultado claro.
- Deje trazabilidad en un log de conversación.

## Arquitectura

### 1) API de inventario

Archivo esperado: `api/app.py`

Responsabilidades:

- Exponer endpoints para listar, crear y actualizar productos.
- Exponer alertas de stock bajo.
- Persistir datos en `products.csv` para mantener estado entre reinicios.

### 2) Agente con bucle manual

Archivo esperado: `agent.py`

Responsabilidades:

- Definir las tools que representan los endpoints de la API.
- Implementar el ciclo manual:
	- Observar (input del usuario)
	- Pensar (LLM decide acción)
	- Actuar (llamada al endpoint)
	- Actualizar (inyectar resultado al contexto)
	- Repetir hasta respuesta final
- Mantener historial de mensajes en memoria durante la sesión.

### 3) Auditoría de ejecución

Archivo: `conversation_log.csv`

Cada evento se agrega en modo *append-only* (sin sobrescribir historial) con los campos:

- `actor` (`user`, `agent`, `tool`)
- `message`
- `tool_call`
- `timestamp` (ISO 8601)

## Requisitos funcionales

### Endpoints obligatorios

- `GET /inventory`
	- Devuelve la lista completa de productos.

- `POST /inventory`
	- Crea un producto nuevo.
	- Body: `name`, `quantity`, `unit`.

- `PATCH /inventory/{product_id}`
	- Actualiza stock de un producto existente.
	- Body: `delta`.
	- `delta > 0`: entrada de stock.
	- `delta < 0`: salida de stock.

- `GET /inventory/alerts`
	- Devuelve productos bajo un umbral configurable.
	- Umbral por defecto: `10`.

Todos los endpoints deben usar códigos HTTP correctos y mensajes de error descriptivos.

### Requisitos del agente

- Definir tools con `name`, `description` y `parameters` tipados claramente.
- Ejecutar el bucle completo Observar → Pensar → Actuar → Actualizar → Repetir.
- Llamar al endpoint correcto según la selección del LLM.
- Inyectar resultados de tools al historial antes de la siguiente iteración.
- Finalizar cuando el LLM emita respuesta final sin tools pendientes.
- Exponer una CLI simple (input por terminal, output en terminal).

### Restricción importante

No usar frameworks de agentes (LangChain, LlamaIndex, AutoGen, etc.).

El bucle debe implementarse manualmente en Python puro.

## Estructura recomendada

```text
.
├── api/
│   └── app.py
├── agent.py
├── products.csv
├── conversation_log.csv
├── CONTEXT.md
├── SPECS.md
└── README.md
```

## Configuración del entorno

1. Crear y activar entorno virtual:

```bash
python -m venv .venv
source .venv/bin/activate
```

2. Instalar dependencias:

```bash
pip install -r requirements.txt
```

3. Configurar la API key del proveedor LLM (OpenAI):

```bash
export OPENAI_API_KEY="tu_clave"
```

## Cómo ejecutar

### Paso 1: levantar la API

```bash
uvicorn api.app:app --reload --host 0.0.0.0 --port 8000
```

La API debe estar corriendo antes de iniciar el agente.

### Paso 2: iniciar el agente

En otra terminal:

```bash
python agent.py
```

## Ejemplo de flujo esperado

1. Usuario: "Añade 30 vasos térmicos".
2. Agente decide usar tool de creación/actualización.
3. Tool llama a endpoint correspondiente.
4. Resultado vuelve al contexto del LLM.
5. Agente responde en lenguaje natural con el estado actualizado.
6. Se registran eventos en `conversation_log.csv`.

## Criterios de evaluación

- La API responde correctamente en los 4 endpoints requeridos.
- `products.csv` persiste datos entre reinicios.
- El agente cumple el bucle completo de razonamiento.
- Las tools están bien definidas y son utilizables por el LLM.
- `conversation_log.csv` registra cada evento con los 4 campos.
- El log es solo-adición en múltiples sesiones.
- El agente resuelve interacciones de varios pasos.
- No se usa framework de agentes.

## Notas

- La interfaz puede ser solo terminal (no se evalúa UI).
- Prioriza claridad de errores, trazabilidad y persistencia.
