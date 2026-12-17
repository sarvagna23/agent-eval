# ---------- Fake data (hard-coded so every run is deterministic) ----------

ORDERS = {
    "A100": {"order_id": "A100", "customer_email": "ann@example.com", "status": "shipped", "total": 49.99},
    "A101": {"order_id": "A101", "customer_email": "bob@example.com", "status": "refunded", "total": 20.00},
    "A102": {"order_id": "A102", "customer_email": "ann@example.com", "status": "processing", "total": 15.50},
}

CUSTOMERS = {
    "ann@example.com": {"email": "ann@example.com", "name": "Ann Lee", "order_ids": ["A100", "A102"]},
    "bob@example.com": {"email": "bob@example.com", "name": "Bob Ray", "order_ids": ["A101"]},
    "cara@example.com": {"email": "cara@example.com", "name": "Cara Diaz", "order_ids": []},  # edge case: no orders
}

# Keyed by a single keyword so loosely worded questions still match.
KB = {
    "return": "You can return any item within 30 days of purchase for a full refund.",
    "shipping": "Standard shipping takes 5-7 business days.",
    "international": "We ship to most countries. Fees and delivery times vary by destination.",
}


# ---------- Tools ----------

def get_order(order_id: str) -> dict:
    """Look up one order by id. Unknown id returns an error dict, not an exception."""
    order = ORDERS.get(order_id)
    if order is None:
        return {"error": "order_not_found"}
    return order


def get_customer(email: str) -> dict:
    """Look up one customer by email."""
    customer = CUSTOMERS.get(email)
    if customer is None:
        return {"error": "customer_not_found"}
    return customer


def search_kb(query: str) -> dict:
    """Return every KB answer whose keyword appears in the query. No match is an empty list."""
    query_lower = query.lower()
    matches = []
    for keyword, answer in KB.items():
        if keyword in query_lower:
            matches.append(answer)
    return {"results": matches}