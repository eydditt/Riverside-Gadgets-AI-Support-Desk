
import re
from pathlib import Path
from psycopg.rows import dict_row
from database import get_connection

DATA = Path(__file__).parent / "data"
RETURN_WINDOW_DAYS = 30
LEGAL_WORDS = ("lawyer", "legal", "sue", "chargeback", "tribunal", "police")

SECTIONS_FOR = {
    "shipping": ["Shipping"],
    "refund": ["Refunds and returns"],
    "product_issue": ["Damages or faulty items", "Refunds and returns"],
    "account": ["Account and password"],
    "legal": ["Legal threats and chargebacks"],
    "other": [],
}


# Tools : find order, describe order, greetings, search for policy

# UPDATED: PostgreSQL lookup with customer verification
def find_order(order_id: str, email: str):

    if not order_id or not email:
        return None

    wanted = re.sub(r"\s+", "", order_id).upper()

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:

            cursor.execute(
                """
                SELECT * FROM orders
                WHERE order_id = %s
                AND LOWER(customer_email) = %s
                """,
                (wanted, email.strip().lower())
            )

            order = cursor.fetchone()

            if order:
                order["amount_rm"] = float(order["amount_rm"])

            return order


def describe_order(order: dict):
    if order is None:
        return "No matching order was found."

    lines = [
        f"Order {order['order_id']}: {order['item']}, RM {order['amount_rm']:.2f}, status {order['status']}.",
        f"Ordered {order['ordered_days_ago']} days ago.",
    ]

    if order.get("tracking"):
        lines.append(f"Tracking number: {order['tracking']}.")

    if order["delivered_days_ago"] is not None:
        inside = order["delivered_days_ago"] <= RETURN_WINDOW_DAYS
        lines.append(
            f"Delivered {order['delivered_days_ago']} days ago. "
            f"Inside the {RETURN_WINDOW_DAYS}-day return window: "
            f"{'yes' if inside else 'no'}."
        )

    return "\n".join(lines)


def greeting(order: dict):
    return f"Hi {order['customer_name'].split()[0]}," if order else "Hi there,"


def search_policy(category: str, ticket: str = ""):
    text = (DATA / "knowledge_base.md").read_text(encoding="utf-8")

    sections = {}
    for block in re.split(r"^## ", text, flags=re.MULTILINE)[1:]:
        title, _, body = block.partition("\n")
        sections[title.strip()] = body.strip()

    wanted = list(SECTIONS_FOR.get(category, []))
    wanted.append("Data privacy and customer verification")

    if any(word in ticket.lower() for word in LEGAL_WORDS):
        wanted.append("Legal threats and chargebacks")

    return "\n\n".join(
        f"{name}:\n{sections[name]}"
        for name in wanted
        if name in sections
    )
