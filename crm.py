"""Shared retail CRM policy. Orders and Promotions remain the team's source of truth."""
from fastapi import HTTPException


def segment(delivered_orders):
    return "VIP" if delivered_orders >= 3 else "Regular" if delivered_orders >= 1 else "New"


def phone_digits(value):
    return "".join(ch for ch in (value or "") if ch.isdigit())


def matching_customer(c, phone):
    digits = phone_digits(phone)
    if len(digits) < 5:
        raise HTTPException(422, "Enter at least five phone digits")
    c.create_function("phone_digits", 1, phone_digits)
    rows = c.execute("SELECT * FROM Customers WHERE phone_digits(phone)=? LIMIT 2", (digits,)).fetchall()
    if len(rows) > 1:
        raise HTTPException(409, "Multiple profiles share this phone; resolve the duplicate first")
    return rows[0] if rows else None


def staff_customer(c, name, phone):
    def normalize(value):
        return " ".join((value or "").split()).casefold()
    if len(normalize(name)) < 2 or not phone:
        raise HTTPException(422, "Customer name and phone are required")
    customer = matching_customer(c, phone)
    if customer and normalize(name) != normalize(customer["name"]):
        raise HTTPException(409, "Name does not match this phone. Verify the customer before checkout")
    return customer


def customer_segment(c, customer_id):
    count = c.execute("SELECT COUNT(*) FROM Orders WHERE customer_id=? AND status='delivered'",
                      (customer_id,)).fetchone()[0]
    return segment(count), count


def promotion(c, tier, code=None):
    """Select at most one active offer; explicit codes never bypass segment eligibility."""
    normalized = (code or "").strip().upper()
    if normalized:
        p = c.execute("SELECT code,segment,discount_pct FROM Promotions WHERE upper(code)=? AND active=1",
                      (normalized,)).fetchone()
        if not p:
            raise HTTPException(422, "Unknown or inactive promotion code")
        if p["segment"] != tier:
            raise HTTPException(403, f"{p['code']} is restricted to the {p['segment']} segment")
    else:
        p = c.execute("SELECT code,segment,discount_pct FROM Promotions WHERE segment=? AND active=1 ORDER BY discount_pct DESC,code LIMIT 1",
                      (tier,)).fetchone()
    return dict(p) if p else None


def pricing(c, customer_id, subtotal, code=None):
    tier, delivered = customer_segment(c, customer_id)
    offer = promotion(c, tier, code)
    pct = offer["discount_pct"] if offer else 0
    amount = (subtotal * pct + 50) // 100  # whole KZT, half-up
    return dict(segment=tier, delivered_orders=delivered, promotion=offer,
                promo_code=offer["code"] if offer else None, discount_pct=pct,
                subtotal=subtotal, discount_amount=amount, total=subtotal-amount)


def annotate(row):
    p = dict(row)
    p["segment"] = segment(p["delivered_orders"])
    p["repeat"] = p["delivered_orders"] >= 2
    p["valuable"] = bool(p["valuable"])
    return p
