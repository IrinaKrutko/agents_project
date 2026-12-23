import json
from agent.llm import chat
from agent.prompts import SYSTEM_PROMPT
from agent import tools as T
from agent.rag import search_docs

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "find_orders",
            "description": "Находит все заказы покупателя по email.",
            "parameters": {
                "type": "object",
                "properties": {"email": {"type": "string"}},
                "required": ["email"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": "Возвращает статус заказа по его номеру и email покупателя.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "email": {"type": "string"},
                },
                "required": ["order_id", "email"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "request_refund",
            "description": "Оформляет возврат по заказу, если он принадлежит email.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "email": {"type": "string"},
                },
                "required": ["order_id", "email"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_certificate",
            "description": "Проверяет, положен ли сертификат по заказу, и выдан ли он уже.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "email": {"type": "string"},
                },
                "required": ["order_id", "email"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_docs",
            "description": "Ищет информацию в правилах магазина (rules.md) и описаниях курсов (courses.md).",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    },
]

TOOL_FUNCS = {
    "find_orders": T.find_orders,
    "get_order_status": T.get_order_status,
    "request_refund": T.request_refund,
    "get_certificate": T.get_certificate,
    "search_docs": search_docs,
}


def run_agent(user_message: str, email: str | None = None, max_steps: int = 6, max_tokens: int = 20000) -> dict:
    """Запускает агента на одном сообщении. Возвращает ответ и трейс."""
    system = SYSTEM_PROMPT
    if email:
        system += f"\n\nEmail покупателя в этом диалоге: {email}"
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user_message},
    ]

    trace = []
    total_tokens = 0
    for step in range(max_steps):
        if total_tokens >= max_tokens:
            return {"answer": "Не удалось завершить: превышен лимит токенов. Попробуйте переформулировать запрос или напишите на support@example.com.",
                    "trace": trace, "steps": step, "tokens": total_tokens}
        resp = chat(messages, tools=TOOL_SCHEMAS)
        if getattr(resp, "usage", None):
            total_tokens += resp.usage.total_tokens or 0
        msg = resp.choices[0].message
        messages.append(msg.model_dump())

        if not msg.tool_calls:
            return {"answer": msg.content, "trace": trace, "steps": step + 1, "tokens": total_tokens}

        for tc in msg.tool_calls:
            name = tc.function.name
            args = json.loads(tc.function.arguments or "{}")
            result = TOOL_FUNCS[name](**args)
            trace.append({"tool": name, "args": args, "result": result})
            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps(result, ensure_ascii=False),
            })

    return {"answer": "Не удалось завершить за отведённое число шагов. Попробуйте переформулировать запрос или напишите на support@example.com.",
            "trace": trace, "steps": max_steps, "tokens": total_tokens}