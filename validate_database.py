"""Validate the Qazaq Republic ERP database and exam data requirements.

Run from any current working directory:
    python /path/to/FBIS-main/validate_database.py

The script runs the application's idempotent startup migration first so that
application-owned tables, indexes and constraints exist before validation.
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import app


DB_PATH = Path(app.DB).resolve()
REQUIRED_MINIMUMS = {
    "Customers": 20,
    "Products": 20,
    "Suppliers": 20,
    "Orders": 20,
    "Inventory": 20,
}


def validate() -> int:
    app.migrate()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    errors: list[str] = []

    print(f"Database: {DB_PATH}")
    print("\nMain-table record counts:")
    for table, minimum in REQUIRED_MINIMUMS.items():
        count = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        status = "OK" if count >= minimum else "FAIL"
        print(f"  {table:<18} {count:>8,}  {status} (minimum {minimum})")
        if count < minimum:
            errors.append(f"{table} has {count} rows; requires at least {minimum}")

    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    print(f"\nSQLite integrity_check: {integrity}")
    if integrity != "ok":
        errors.append(f"SQLite integrity_check returned {integrity}")

    fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
    print(f"Foreign-key violations: {len(fk_errors)}")
    if fk_errors:
        errors.append(f"Foreign-key violations: {fk_errors[:5]}")

    checks = {
        "negative product prices": "SELECT COUNT(*) FROM Products WHERE price<0",
        "negative stock or reorder levels": "SELECT COUNT(*) FROM Inventory WHERE stock_qty<0 OR reorder_level<0",
        "invalid order item quantity or price": "SELECT COUNT(*) FROM OrderItems WHERE quantity<=0 OR unit_price<0",
        "invalid order totals": "SELECT COUNT(*) FROM Orders WHERE total<0 OR COALESCE(discount_amount,0)<0 OR COALESCE(discount_amount,0)>total",
        "duplicate supplier-product pairs": "SELECT COUNT(*) FROM (SELECT supplier_id,product_id FROM SupplierProducts GROUP BY supplier_id,product_id HAVING COUNT(*)>1)",
        "orphan inventory movements": "SELECT COUNT(*) FROM InventoryMovements m LEFT JOIN Inventory i ON i.store_id=m.store_id AND i.variant_id=m.variant_id WHERE i.store_id IS NULL",
        "invalid inventory movement arithmetic": "SELECT COUNT(*) FROM InventoryMovements WHERE quantity_delta != stock_after-stock_before OR stock_before<0 OR stock_after<0",
        "orders before customer registration": "SELECT COUNT(*) FROM Orders o JOIN Customers c ON c.customer_id=o.customer_id WHERE datetime(o.created_at)<datetime(c.created_at)",
        "cancelled orders still marked paid": "SELECT COUNT(*) FROM Orders WHERE status='cancelled' AND payment_status='paid'",
        "paid or refunded orders missing matching payment ledger": """SELECT COUNT(*) FROM Orders o LEFT JOIN Payments p ON p.order_id=o.order_id
            WHERE o.payment_status IN ('paid','refunded') AND (p.payment_id IS NULL OR p.status!=o.payment_status)""",
    }
    print("\nBusiness integrity checks:")
    for label, query in checks.items():
        count = conn.execute(query).fetchone()[0]
        status = "OK" if count == 0 else "FAIL"
        print(f"  {label:<43} {count:>6}  {status}")
        if count:
            errors.append(f"{label}: {count}")

    # Stock ledger invariant: opening snapshot + every later signed movement
    # must reconcile to the current Inventory quantity for each store/variant.
    ledger_mismatches = conn.execute("""SELECT COUNT(*) FROM Inventory i
        LEFT JOIN (SELECT store_id,variant_id,SUM(quantity_delta) AS ledger_qty
                   FROM InventoryMovements GROUP BY store_id,variant_id) m
          ON m.store_id=i.store_id AND m.variant_id=i.variant_id
        WHERE COALESCE(m.ledger_qty,0) != i.stock_qty""").fetchone()[0]
    print(f"  {'inventory vs movement ledger reconciliation':<43} {ledger_mismatches:>6}  {'OK' if ledger_mismatches == 0 else 'FAIL'}")
    if ledger_mismatches:
        errors.append(f"Inventory ledger does not reconcile for {ledger_mismatches} store/variant rows")

    # Order totals are checked against their immutable line prices less any locked-in discount.
    total_mismatches = conn.execute("""SELECT COUNT(*) FROM Orders o
        JOIN (SELECT order_id,SUM(quantity*unit_price) AS gross FROM OrderItems GROUP BY order_id) x
          ON x.order_id=o.order_id
        WHERE o.status!='cancelled' AND o.total != x.gross-COALESCE(o.discount_amount,0)""").fetchone()[0]
    print(f"  {'order totals vs order-item lines':<43} {total_mismatches:>6}  {'OK' if total_mismatches == 0 else 'FAIL'}")
    if total_mismatches:
        errors.append(f"Order total mismatches: {total_mismatches}")

    table_count = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone()[0]
    movement_count = conn.execute("SELECT COUNT(*) FROM InventoryMovements").fetchone()[0]
    print(f"\nApplication tables: {table_count}")
    print(f"Inventory movement rows: {movement_count:,}")
    conn.close()

    if errors:
        print("\nVALIDATION FAILED:")
        for error in errors:
            print(f"  - {error}")
        return 1
    print("\nDATABASE VALIDATION PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(validate())
