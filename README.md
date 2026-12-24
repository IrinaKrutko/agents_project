# Агент поддержки магазина онлайн-курсов

Проект по курсу «Разработка ИИ-агентов». Агент отвечает покупателям магазина: находит заказы по email, показывает статус, проверяет сертификаты, оформляет возвраты по правилам, отвечает на вопросы о курсах по документам.

## Структура

- `data/` — `shop.sql` (база), `courses.md` (описания курсов), `rules.md` (правила магазина), `project.pdf` (ТЗ)
- `agent/` — агент:
  - `db.py` — подключение к SQLite
  - `tools.py` — инструменты: `find_orders`, `get_order_status`, `request_refund`, `get_certificate`
  - `rag.py` — поиск по `rules.md` и `courses.md` (`search_docs`)
  - `prompts.py` — системный промпт
  - `llm.py` — клиент локальной LLM (OpenAI-совместимый эндпоинт)
  - `loop.py` — главный цикл агента (свой, без фреймворка), лимиты шагов и токенов
  - `tracing.py` — сохранение трейсов прогонов
- `eval/` — `cases.json` (31 кейс), `run_eval.py` (прогон 3x, метрики), `results.json`
- `traces/` — трейсы прогонов (в `.gitignore`, создаётся при запуске)

## Запуск

    python -m venv .venv
    source .venv/Scripts/activate   # Git Bash на Windows
    pip install -r requirements.txt

Создай `.env`:

    LLM_BASE_URL=http://77.50.203.6/v1
    LLM_API_KEY=<секрет>
    LLM_MODEL=qwen3.6-27b

Проверка агента:

    python -c "
    from dotenv import load_dotenv; load_dotenv('.env')
    from agent.loop import run_agent
    r = run_agent('Покажи мои заказы', email='boris.kovalev@example.com')
    print(r['answer'])
    "

Прогон eval:

    python eval/run_eval.py

Результаты сохраняются в `eval/results.json`, трейсы — в `traces/`.

## Инструменты агента

| Инструмент | Что делает |
|---|---|
| `find_orders(email)` | все заказы покупателя |
| `get_order_status(order_id, email)` | статус заказа, только своего |
| `request_refund(order_id, email)` | возврат с проверкой правил (дата старта, дата оплаты, прогресс) |
| `get_certificate(order_id, email)` | проверка сертификата (оплата, прогресс ≥80%, запись в `certificates`) |
| `search_docs(query)` | поиск по `rules.md` и `courses.md` |

## Результаты

Базовая часть + 5 фич: **31 кейс × 3 прогона = 93 запуска, успешность 100%**,
292 292 токена, 10,6 с на прогон в среднем.

Фичи: безопасность, анализ ошибок, RAG, трейсы, лимиты.

Подробности — в `REPORT.md`.

## Видео-отчёт

https://disk.360.yandex.ru/i/EZGxSdWN3KTipQ
