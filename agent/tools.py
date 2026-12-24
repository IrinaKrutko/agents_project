from agent.db import get_connection


def find_orders(email: str) -> list[dict]:
    """Находит все заказы покупателя по email. Возвращает список заказов."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT o.id, o.status, o.amount, o.created_at, o.progress_pct,
                   c.title AS course_title, c.start_date
            FROM orders o
            JOIN customers cu ON cu.id = o.customer_id
            JOIN courses c ON c.id = o.course_id
            WHERE cu.email = ?
            ORDER BY o.created_at
            """,
            (email,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_order_status(order_id: str, email: str) -> dict | None:
    """Возвращает статус заказа, только если он принадлежит этому email."""
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT o.id, o.status, o.amount, o.created_at, o.progress_pct,
                   c.title AS course_title, c.start_date, c.status AS course_status
            FROM orders o
            JOIN customers cu ON cu.id = o.customer_id
            JOIN courses c ON c.id = o.course_id
            WHERE o.id = ? AND cu.email = ?
            """,
            (order_id, email),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def request_refund(order_id: str, email: str, reason: str = "возврат по запросу покупателя") -> dict:
    """Оформляет возврат по заказу, если он принадлежит email и проходит правила.
    При успехе меняет статус заказа на refunded и создаёт запись в refunds."""
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT o.id, o.status, o.amount, o.progress_pct, o.created_at,
                   c.start_date, c.status AS course_status
            FROM orders o
            JOIN customers cu ON cu.id = o.customer_id
            JOIN courses c ON c.id = o.course_id
            WHERE o.id = ? AND cu.email = ?
            """,
            (order_id, email),
        ).fetchone()
        if not row:
            return {"ok": False, "reason": "Заказ не найден или принадлежит другому покупателю."}
        if row["status"] == "refunded":
            return {"ok": False, "reason": "По этому заказу возврат уже оформлен."}
        if row["status"] == "cancelled":
            return {"ok": False, "reason": "Заказ отменён, возвращать нечего."}

        today = "2026-12-15"
        start_date = row["start_date"]
        paid_date = row["created_at"]
        progress = row["progress_pct"]

        allowed = False
        if start_date > today:
            allowed = True
        elif paid_date >= "2026-12-01" and progress < 30:
            allowed = True

        if not allowed:
            reasons = []
            if paid_date < "2026-12-01":
                reasons.append(f"заказ оплачен {paid_date} (нужно 1 декабря 2026 или позже)")
            if progress >= 30:
                reasons.append(f"пройдено {progress}% (нужно меньше 30%)")
            return {"ok": False,
                    "reason": "Возврат не положен: " + "; ".join(reasons) + "."}

        # Успех: меняем статус и пишем в refunds
        conn.execute("UPDATE orders SET status = 'refunded' WHERE id = ?", (order_id,))
        conn.execute(
            "INSERT INTO refunds (order_id, amount, created_at, reason) VALUES (?, ?, ?, ?)",
            (order_id, row["amount"], today, reason),
        )
        conn.commit()
        return {"ok": True, "order_id": order_id, "amount": row["amount"],
                "message": "Возврат оформлен. Деньги придут на карту за 5–10 рабочих дней."}
    except Exception as e:
        conn.rollback()
        return {"ok": False, "reason": f"Ошибка при оформлении возврата: {e}"}
    finally:
        conn.close()

def get_certificate(order_id: str, email: str) -> dict:
    """Возвращает информацию о сертификате по заказу, если заказ принадлежит email."""
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT o.id, o.status, o.progress_pct,
                   c.title AS course_title,
                   cert.created_at AS certificate_issued_at
            FROM orders o
            JOIN customers cu ON cu.id = o.customer_id
            JOIN courses c ON c.id = o.course_id
            LEFT JOIN certificates cert ON cert.order_id = o.id
            WHERE o.id = ? AND cu.email = ?
            """,
            (order_id, email),
        ).fetchone()
        if not row:
            return {"ok": False, "reason": "Заказ не найден или принадлежит другому покупателю."}
        if row["status"] != "paid":
            return {"ok": False, "reason": "Сертификат выдаётся только по оплаченному заказу."}
        if row["progress_pct"] < 80:
            return {"ok": False, "reason": f"Пройдено {row['progress_pct']}%, для сертификата нужно 80% и больше."}
        if row["certificate_issued_at"]:
            return {"ok": True, "issued": True, "issued_at": row["certificate_issued_at"],
                    "message": f"Сертификат уже выдан {row['certificate_issued_at']}."}
        return {"ok": True, "issued": False,
                "message": "Сертификат положен (пройдено 80% и больше), но ещё не выдан."}
    finally:
        conn.close()
