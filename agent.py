from __future__ import annotations

import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
CONVERSATION_LOG = BASE_DIR / "conversation_log.csv"
LOG_HEADERS = ["actor", "message", "tool_call", "timestamp"]
API_BASE_URL = os.getenv("INVENTORY_API_BASE_URL", "http://127.0.0.1:8000")
USING_GROQ = bool(os.getenv("GROQ_API_KEY")) and not bool(os.getenv("OPENAI_API_KEY"))
DEFAULT_MODEL = "llama-3.1-8b-instant" if USING_GROQ else "gpt-4.1-mini"
MODEL_NAME = os.getenv("OPENAI_MODEL") or os.getenv("GROQ_MODEL") or DEFAULT_MODEL

SYSTEM_PROMPT = """
Eres un asistente de inventario para una tienda de suministros de cafeterias.

Objetivo:
- Responder preguntas sobre inventario usando las tools disponibles.
- Registrar entregas (sumar stock) y ventas (restar stock).
- Avisar sobre productos con stock bajo.

Reglas:
- Si necesitas datos o cambios de inventario, usa tools.
- Si hay ambiguedad, pide aclaracion breve.
- Da respuestas concisas y utiles para negocio.
- Cuando consultes alertas de stock bajo, lista TODOS los productos devueltos sin omitir ninguno.
- Si el resultado de tool incluye el campo `low_stock_summary`, usalo como base y respeta todos sus items.
""".strip()

TOOLS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "list_inventory",
            "description": "List all products currently stored in inventory.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_product",
            "description": "Create a new product in inventory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Product name."},
                    "quantity": {
                        "type": "integer",
                        "description": "Initial quantity of product.",
                    },
                    "unit": {"type": "string", "description": "Unit of measure."},
                },
                "required": ["name", "quantity", "unit"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_stock",
            "description": (
                "Update stock of an existing product by product_id using delta. "
                "Use positive delta for inbound stock and negative delta for sales."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "product_id": {
                        "type": "integer",
                        "description": "Existing product identifier.",
                    },
                    "delta": {
                        "type": "integer",
                        "description": "Quantity change, positive or negative.",
                    },
                },
                "required": ["product_id", "delta"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_low_stock_alerts",
            "description": "Get products below low-stock threshold.",
            "parameters": {
                "type": "object",
                "properties": {
                    "threshold": {
                        "type": "integer",
                        "description": "Alert threshold. Defaults to 10.",
                    }
                },
                "required": [],
            },
        },
    },
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_log_file() -> None:
    if CONVERSATION_LOG.exists():
        return

    with CONVERSATION_LOG.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=LOG_HEADERS)
        writer.writeheader()


def append_log(actor: str, message: str, tool_call: str = "") -> None:
    ensure_log_file()
    with CONVERSATION_LOG.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=LOG_HEADERS)
        writer.writerow(
            {
                "actor": actor,
                "message": message,
                "tool_call": tool_call,
                "timestamp": now_iso(),
            }
        )


def _handle_http_error(response: requests.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        body = {"detail": response.text}
    return json.dumps(
        {
            "ok": False,
            "status_code": response.status_code,
            "error": body,
        },
        ensure_ascii=True,
    )


def _build_low_stock_summary(products: List[Dict[str, Any]], threshold: int) -> str:
    if not products:
        return f"No hay productos por debajo del umbral {threshold}."

    lines = [f"Productos por debajo de {threshold}:"]
    for product in products:
        lines.append(
            f"- {product['name']}: {product['quantity']} {product['unit']}"
        )
    return "\n".join(lines)


def call_tool(name: str, arguments: Dict[str, Any]) -> str:
    if name == "list_inventory":
        response = requests.get(f"{API_BASE_URL}/inventory", timeout=20)
        if response.ok:
            return json.dumps({"ok": True, "data": response.json()}, ensure_ascii=True)
        return _handle_http_error(response)

    if name == "create_product":
        response = requests.post(
            f"{API_BASE_URL}/inventory", json=arguments, timeout=20
        )
        if response.ok:
            return json.dumps({"ok": True, "data": response.json()}, ensure_ascii=True)
        return _handle_http_error(response)

    if name == "update_stock":
        product_id = arguments.get("product_id")
        payload = {"delta": arguments.get("delta")}
        response = requests.patch(
            f"{API_BASE_URL}/inventory/{product_id}", json=payload, timeout=20
        )
        if response.ok:
            return json.dumps({"ok": True, "data": response.json()}, ensure_ascii=True)
        return _handle_http_error(response)

    if name == "get_low_stock_alerts":
        threshold = arguments.get("threshold", 10)
        response = requests.get(
            f"{API_BASE_URL}/inventory/alerts", params={"threshold": threshold}, timeout=20
        )
        if response.ok:
            products = response.json()
            return json.dumps(
                {
                    "ok": True,
                    "data": products,
                    "threshold": threshold,
                    "low_stock_summary": _build_low_stock_summary(products, threshold),
                },
                ensure_ascii=True,
            )
        return _handle_http_error(response)

    return json.dumps(
        {
            "ok": False,
            "error": f"Unknown tool: {name}",
        },
        ensure_ascii=True,
    )


def parse_tool_args(arguments: str) -> Dict[str, Any]:
    if not arguments:
        return {}
    try:
        parsed = json.loads(arguments)
    except json.JSONDecodeError:
        return {}
    if isinstance(parsed, dict):
        return parsed
    return {}


def agent_loop(client: OpenAI, messages: List[Dict[str, Any]]) -> str:
    max_rounds = 8

    for _ in range(max_rounds):
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
        )

        message = response.choices[0].message
        tool_calls = message.tool_calls or []

        if not tool_calls:
            final_text = (message.content or "").strip()
            if not final_text:
                final_text = (
                    "No pude generar una respuesta final. Verifica que la API este activa "
                    "y vuelve a intentarlo."
                )
            return final_text

        messages.append(
            {
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {
                            "name": call.function.name,
                            "arguments": call.function.arguments,
                        },
                    }
                    for call in tool_calls
                ],
            }
        )

        for call in tool_calls:
            tool_name = call.function.name
            args = parse_tool_args(call.function.arguments)
            tool_result = call_tool(tool_name, args)

            append_log("tool", tool_result, tool_name)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "name": tool_name,
                    "content": tool_result,
                }
            )

    return "Alcance maximo de iteraciones alcanzado sin respuesta final."


def main() -> None:
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("GROQ_API_KEY")
    if not api_key:
        print("Falta OPENAI_API_KEY o GROQ_API_KEY en variables de entorno.")
        print("Configura la clave en .env y vuelve a ejecutar este agente.")
        return

    base_url = os.getenv("OPENAI_BASE_URL")
    if not base_url and os.getenv("GROQ_API_KEY") and not os.getenv("OPENAI_API_KEY"):
        base_url = "https://api.groq.com/openai/v1"

    client_kwargs: Dict[str, Any] = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url

    client = OpenAI(**client_kwargs)

    print("Agente de inventario iniciado. Escribe 'salir' para terminar.")

    messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]

    while True:
        user_input = input("Tu mensaje: ").strip()
        if user_input.lower() in {"salir", "exit", "quit"}:
            print("Sesion finalizada.")
            break

        if not user_input:
            continue

        append_log("user", user_input)

        messages.append(
            {
                "role": "user",
                "content": user_input,
            }
        )

        try:
            reply = agent_loop(client, messages)
        except requests.RequestException as error:
            reply = (
                "No pude comunicarme con la API de inventario. "
                "Asegurate de que este ejecutandose en "
                f"{API_BASE_URL}. Error: {error}"
            )
        except Exception as error:
            reply = f"Ocurrio un error inesperado: {error}"

        print(f"Agente: {reply}")
        append_log("agent", reply)

        messages.append({"role": "assistant", "content": reply})


if __name__ == "__main__":
    main()
