"""Process & Supply Chain figures (AS-IS, TO-BE, supply-chain workflow). Run: python process_diagrams.py"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle

FIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
NAVY, BLUE, GREY, RED, GREEN, AMBER = "#1f3864", "#2f5597", "#5b6577", "#c0392b", "#2e8b57", "#e58a27"
BW, BH, STEP, X0 = 2.2, 0.95, 2.55, 2.75


def xc(i):
    return X0 + STEP * i


class Canvas:
    def __init__(self, title, lanes, ncols, lane_h=1.95, footer_h=1.5):
        self.lane_h, self.lanes, self.n = lane_h, lanes, len(lanes)
        self.W = X0 + STEP * (ncols - 1) + 1.6
        self.H = self.n * lane_h + 1.0 + footer_h
        self.top = self.H - 0.9
        self.fig, self.ax = plt.subplots(figsize=(self.W, self.H))
        self.ax.set_xlim(0, self.W); self.ax.set_ylim(0, self.H); self.ax.axis("off")
        self.ax.text(0.3, self.H - 0.45, title, fontsize=17, fontweight="bold", color=NAVY, va="center")
        for k, name in enumerate(lanes):
            y1 = self.top - k * lane_h
            self.ax.add_patch(Rectangle((0.3, y1 - lane_h), self.W - 0.6, lane_h, fc="#fafbfd", ec="#6b7488", lw=1.4))
            self.ax.add_patch(Rectangle((0.3, y1 - lane_h), 1.05, lane_h, fc=BLUE, ec="#6b7488", lw=1.4))
            self.ax.text(0.82, y1 - lane_h / 2, name, rotation=90, color="white", fontsize=10.5, fontweight="bold", ha="center", va="center")

    def ly(self, lane):
        return self.top - lane * self.lane_h - self.lane_h / 2

    def box(self, col, lane, text, fc="white", ec=NAVY, dy=0, w=BW, dashed=False, fs=8.8, cx=None, h=None):
        x, y = (xc(col) if cx is None else cx), self.ly(lane) + dy
        h = h or BH
        self.ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.12",
                                         fc=fc, ec=ec, lw=1.8, ls="--" if dashed else "-"))
        self.ax.text(x, y, text, ha="center", va="center", fontsize=fs, color="#1b2433", linespacing=1.25)
        return dict(x=x, y=y, w=w)

    def arrow(self, pts, color="#334", ls="-", label=None, lpos=0):
        xs, ys = zip(*pts)
        self.ax.plot(xs[:-1], ys[:-1], color=color, lw=1.7, ls=ls, solid_capstyle="round")
        self.ax.annotate("", xy=pts[-1], xytext=pts[-2], arrowprops=dict(arrowstyle="-|>", color=color, lw=1.7, ls=ls, shrinkA=0, shrinkB=0))
        if label:
            mx, my = (pts[lpos][0] + pts[lpos + 1][0]) / 2, (pts[lpos][1] + pts[lpos + 1][1]) / 2
            self.ax.text(mx, my + 0.13, label, fontsize=8.5, color=color, ha="center", va="bottom", style="italic")

    @staticmethod
    def R(b): return (b["x"] + b["w"] / 2, b["y"])
    @staticmethod
    def L(b): return (b["x"] - b["w"] / 2, b["y"])
    @staticmethod
    def T(b): return (b["x"], b["y"] + BH / 2)
    @staticmethod
    def B(b): return (b["x"], b["y"] - BH / 2)

    def pain(self, b, n):
        x, y = b["x"] - b["w"] / 2 + 0.05, b["y"] + BH / 2 - 0.02
        self.ax.add_patch(Circle((x, y), 0.19, fc=RED, ec="white", lw=1.5, zorder=5))
        self.ax.text(x, y, str(n), color="white", fontsize=9.5, fontweight="bold", ha="center", va="center", zorder=6)

    def start(self, col, lane, cx=None):
        x, y = (xc(col) if cx is None else cx), self.ly(lane)
        self.ax.add_patch(Circle((x, y), 0.2, fc="white", ec=GREEN, lw=2.6)); return dict(x=x, y=y, w=0.4, r=True)

    def footer(self, text, fs=10, color=GREY):
        self.ax.text(0.4, 0.75, text, fontsize=fs, color=color, va="center", linespacing=1.5)

    def save(self, name):
        self.fig.savefig(os.path.join(FIG, name), dpi=130, bbox_inches="tight", facecolor="white"); plt.close(self.fig)


def asis():
    c = Canvas("AS-IS — manual order handling and replenishment (simulated process)",
               ["CUSTOMER", "ORDER STAFF", "MANAGER", "SUPPLIER"], 7)
    a1 = c.box(0, 0, "Order by phone,\nmessenger or in store")
    o1 = c.box(1, 1, "Write order in\nnotebook / sheet")
    o2 = c.box(2, 1, "Phone the store:\n\"is it in stock?\"")
    o3 = c.box(3, 1, "Ask for bank transfer,\ncheck receipt by hand")
    o4 = c.box(4, 1, "Pack, hand to courier")
    o5 = c.box(5, 1, "Tell customer by msg;\nupdate sheet later")
    a2 = c.box(6, 0, "Receive parcel,\nno live tracking")
    r1 = c.box(2, 2, "Periodic manual\nstock count")
    r2 = c.box(3, 2, "Shortage noticed late;\ncall / e-mail supplier")
    p1 = c.box(4, 3, "Deliver goods\n(date, qty by phone)")
    r3 = c.box(5, 2, "Re-type received qty\ninto spreadsheet")
    c.arrow([c.R(a1), (xc(1), a1["y"]), c.T(o1)])
    c.arrow([c.R(o1), c.L(o2)]); c.arrow([c.R(o2), c.L(o3)]); c.arrow([c.R(o3), c.L(o4)]); c.arrow([c.R(o4), c.L(o5)])
    c.arrow([c.R(o5), (xc(6), o5["y"]), c.B(a2)], label="", lpos=0)
    c.arrow([c.R(r1), c.L(r2)]); c.arrow([c.R(r2), (xc(4), r2["y"]), c.T(p1)][:2] + [(xc(4), r2["y"]), (xc(4), p1["y"] + BH / 2)])
    c.arrow([c.L(p1)[0:1] and (xc(4) + BW / 2, p1["y"]), (xc(5), p1["y"]), c.B(r3)])
    for b, n in ((o2, 1), (o3, 2), (o5, 3), (r1, 4), (r2, 4), (p1, 5)):
        c.pain(b, n)
    c.footer("Where time is lost:   (1) stock is checked by phone, customer waits   (2) payment verified by hand   (3) status and stock updated late, so overselling is possible\n"
             "(4) shortages are found only at the next count   (5) supplier date and quantity are agreed ad hoc and re-typed.\n"
             "Assumed process for the project simulation; it is not a verified description of Qazaq Republic's real operations.", fs=9.8)
    c.save("fig_bpmn_asis.png")


def tobe():
    c = Canvas("TO-BE — automated order lifecycle in the information system", ["CUSTOMER", "SYSTEM", "STORE STAFF"], 7)
    a1 = c.box(0, 0, "Place online order\n(cart, size / colour)")
    s1 = c.box(1, 1, "Check stock, assign\nstore, reserve → NEW", fc="#eef4ff")
    a2 = c.box(2, 0, "Pay\n(test mode)")
    s2 = c.box(3, 1, "Payment → PAID,\npacking unlocked", fc="#eef4ff")
    t1 = c.box(3, 2, "Pack order\n→ PACKED")
    t2 = c.box(4, 2, "Dispatch order\n→ SHIPPED")
    t3 = c.box(5, 2, "Confirm delivery\n→ DELIVERED")
    a3 = c.box(6, 0, "Receive parcel,\ntrack status online")
    k = c.box(0, 2, "Cancel\n(only NEW / PACKED)", ec=RED)
    s4 = c.box(0, 1, "Restore stock,\nlog cancellation", fc="#fdecea", ec=RED)
    note = c.box(0, 1, "Every step is saved in OrderStatusHistory\n(time, user). Stock at or below minimum\nraises a low-stock alert → supply chain.",
                 fc="#fffaf0", ec=AMBER, w=4.4, h=1.2, dashed=True, fs=8.8, cx=xc(4.9))
    c.arrow([c.R(a1), (xc(1), a1["y"]), c.T(s1)], label="")
    c.arrow([c.R(s1), (xc(1.5), s1["y"]), (xc(1.5), a2["y"]), c.L(a2)])
    c.arrow([c.R(a2), (xc(2.5), a2["y"]), (xc(2.5), s2["y"]), c.L(s2)])
    c.arrow([c.B(s2), c.T(t1)])
    c.arrow([c.R(t1), c.L(t2)]); c.arrow([c.R(t2), c.L(t3)])
    c.arrow([c.R(t3), (xc(6), t3["y"]), c.B(a3)])
    c.arrow([c.T(k), c.B(s4)], color=RED)
    c.footer("Rules enforced by the system:  allowed order is NEW → PACKED → SHIPPED → DELIVERED (no skipping);  unpaid orders cannot be packed;\n"
             "store staff can change only their own store's orders;  customers can only view their own orders;  a cancelled order cannot be advanced.", fs=10)
    c.save("fig_bpmn_tobe.png")


def supply(example):
    c = Canvas("Supply chain workflow — from low-stock alert to stock increase", ["SYSTEM", "MANAGER / STORE", "SUPPLIER"], 7)
    l1 = c.box(0, 0, "Stock ≤ minimum\n→ LOW-STOCK ALERT", fc="#fdecea", ec=RED)
    l2 = c.box(1, 0, "Suggest reorder qty,\nsupplier, lead time", fc="#eef4ff")
    m1 = c.box(2, 1, "Review alert,\nchoose supplier")
    m2 = c.box(3, 1, "Create purchase order\n(status: ordered)")
    p1 = c.box(4, 2, "Prepare and deliver\nwithin lead time")
    m3 = c.box(5, 1, "Receive goods\n(PO → received)")
    l3 = c.box(6, 0, "Stock += qty, ledger\nentry, alert clears", fc="#eaf6ee", ec=GREEN)
    c.arrow([c.R(l1), c.L(l2)])
    c.arrow([c.R(l2), (xc(2), l2["y"]), c.T(m1)])
    c.arrow([c.R(m1), c.L(m2)])
    c.arrow([c.R(m2), (xc(4), m2["y"]), c.T(p1)])
    c.arrow([(xc(4) + BW / 2, p1["y"]), (xc(5), p1["y"]), c.B(m3)])
    c.arrow([c.R(m3), (xc(6), m3["y"]), c.B(l3)])
    c.footer(example + "\nSupplier directory shows name, contact and delivery days; the purchase order can hold several lines for one supplier; "
             "receiving is allowed only once.", fs=10)
    c.save("fig_supplychain.png")


if __name__ == "__main__":
    import sqlite3
    con = sqlite3.connect(os.path.join(os.path.dirname(FIG), "data", "qazaq_republic.db"))
    r = con.execute("""SELECT p.name,v.size,v.colour,i.stock_qty,i.reorder_level,s.name,s.delivery_days,MAX(i.reorder_level*2-i.stock_qty,i.reorder_level)
        FROM Inventory i JOIN ProductVariants v ON v.variant_id=i.variant_id JOIN Products p ON p.product_id=v.product_id
        JOIN SupplierProducts sp ON sp.product_id=p.product_id JOIN Suppliers s ON s.supplier_id=sp.supplier_id
        WHERE i.stock_qty<=i.reorder_level ORDER BY i.stock_qty,s.delivery_days LIMIT 1""").fetchone()
    con.close()
    ex = (f"Example from the demo data: {r[0]} ({r[1]}, {r[2]}) — stock {r[3]}, minimum {r[4]}, suggested reorder {r[7]}, "
          f"supplier {r[5]}, delivery {r[6]} days." if r else "Example: stock 5, minimum 15, suggested reorder 30.")
    asis(); tobe(); supply(ex)
    print("figures written")
