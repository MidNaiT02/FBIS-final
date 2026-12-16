"""Static acceptance checks for the Qazaq Republic frontend refresh.

These tests validate document structure, accessibility hooks, responsive styling,
and reduced-motion safeguards. They do not replace real-browser or Lighthouse audits.
"""
from pathlib import Path
import re
import unittest
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
TOKENS = (ROOT / "static" / "tokens.css").read_text(encoding="utf-8")
CSS = (ROOT / "static" / "globals.css").read_text(encoding="utf-8")


class DocumentProbe(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.landmarks = set()
        self.labels = []
        self.images = []
        self.headings = []
        self.links = []
        self._heading = None
        self._heading_text = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag in {"header", "nav", "main", "footer", "section"}:
            self.landmarks.add(tag)
        if tag == "label":
            self.labels.append(attrs.get("for"))
        if tag == "img":
            self.images.append(attrs.get("alt"))
        if tag == "a":
            self.links.append(attrs)
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._heading = tag
            self._heading_text = []

    def handle_endtag(self, tag):
        if self._heading == tag:
            self.headings.append((tag, "".join(self._heading_text).strip()))
            self._heading = None
            self._heading_text = []

    def handle_data(self, data):
        if self._heading:
            self._heading_text.append(data)


class FrontendAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = DocumentProbe()
        cls.doc.feed(HTML)

    def test_qazaq_republic_brand_and_retail_copy(self):
        self.assertIn("QAZAQ REPUBLIC", HTML)
        self.assertIn("Everyday pieces", HTML)
        self.assertIn("retail", HTML.lower())

    def test_semantic_landmarks_and_skip_link(self):
        self.assertTrue({"header", "nav", "main", "footer", "section"}.issubset(self.doc.landmarks))
        self.assertIn('id="skipLink" class="skip-link" href="#access"', HTML)

    def test_access_tabs_and_live_feedback_are_present(self):
        for element_id in ("tabSign", "tabReg", "signForm", "regForm", "lm", "rm"):
            self.assertIn(element_id, self.doc.ids)
        self.assertIn('aria-live="polite"', HTML)
        self.assertIn("aria-selected", HTML)

    def test_labelled_login_and_registration_controls(self):
        for element_id in ("lu", "lp", "rn", "rp", "rc", "ru", "rpass"):
            self.assertRegex(HTML, rf'<label[^>]+for="{element_id}"')

    def test_cinematic_and_handmade_design_tokens_exist(self):
        for token in ("--ink-800", "--paper-100", "--amber-300", "--rose-500", "--font-display", "--font-hand", "--glow-warm"):
            self.assertIn(token, TOKENS)
        self.assertIn("feTurbulence", HTML + CSS)
        self.assertIn("speech-note", CSS)

    def test_mobile_layout_and_reduced_motion_are_defined(self):
        self.assertRegex(CSS, r"@media\s*\(max-width:\s*720px\)")
        self.assertIn("prefers-reduced-motion:reduce", CSS)
        self.assertIn("prefers-contrast:more", CSS)

    def test_keyboard_focus_states_and_roles(self):
        self.assertIn(":focus-visible", CSS)
        self.assertIn("role=\"tablist\"", HTML)
        self.assertIn("role=\"tabpanel\"", HTML)
        self.assertIn('aria-label="Application sections"', HTML)

    def test_reveal_motion_uses_intersection_observer_and_reduced_motion(self):
        self.assertIn("IntersectionObserver", HTML)
        self.assertIn("reduceMotion.matches", HTML)
        self.assertIn("requestAnimationFrame", HTML)

    def test_main_backend_flows_remain_wired(self):
        for endpoint in ("/catalog", "/orders", "/my/orders", "/crm/segments", "/low-stock", "/suppliers", "/purchase-orders", "/ai/forecast", "/kpis"):
            self.assertIn(endpoint, HTML)

    def test_robots_and_sitemap_routes_are_defined(self):
        app_source = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn('@app.get("/robots.txt"', app_source)
        self.assertIn('@app.get("/sitemap.xml")', app_source)
        self.assertIn("Disallow: /api/", app_source)

    def test_og_art_and_metadata_are_present(self):
        self.assertIn('property="og:title"', HTML)
        self.assertIn('name="description"', HTML)
        self.assertTrue((ROOT / "static" / "og-qazaq-republic.svg").exists())


    def test_catalogue_displays_product_art_and_keeps_catalogue_first_on_mobile(self):
        self.assertIn('class="product-art"', HTML)
        self.assertIn("class=\"garment-shape\"", HTML)
        self.assertIn(".product-art-mark", CSS)
        self.assertNotIn("order:-1", CSS)

    def test_checkout_creates_order_before_customer_payment(self):
        checkout = HTML[HTML.index("async function checkout"):HTML.index("async function myorders")]
        self.assertIn("POST','/orders", checkout)
        self.assertNotIn("/pay", checkout)
        self.assertIn("await myorders()", checkout)
        self.assertIn("Place order</button>", HTML)
        self.assertIn("Pay</button>", HTML)
        self.assertIn("store_id", HTML)

    def test_my_orders_uses_manual_refresh_and_shows_assigned_store(self):
        myorders = HTML[HTML.index("async function myorders"):HTML.index("async function pay")]
        self.assertIn("Assigned store:", myorders)
        self.assertIn("store_id", myorders)
        self.assertIn("onclick=\"myorders()\"", myorders)
        self.assertNotIn("setTimeout(myorders", myorders)

    def test_customer_can_request_an_item_return(self):
        self.assertIn("makeCustomerReturn", HTML)
        self.assertIn("customerReturn", HTML)
        self.assertIn("POST','/returns", HTML)

    def test_store_stock_adjustment_is_exposed_in_the_ui(self):
        self.assertIn("saveStockAdjustment", HTML)
        self.assertIn("PUT','/stock", HTML)
        self.assertIn("Manual adjustment", HTML)

    def test_long_table_feedback_panels_are_before_the_tables(self):
        low_start = HTML.index("async function lowstock")
        low_end = HTML.index("async function createPO", low_start)
        low = HTML[low_start:low_end]
        self.assertLess(low.index('id="lowmsg"'), low.index("<table"))
        crm_start = HTML.index("async function crm()")
        crm_end = HTML.index("async function showCustomerHistory", crm_start)
        crm = HTML[crm_start:crm_end]
        self.assertLess(crm.index('id="historybox"'), crm.index("<table"))
        self.assertIn("showCustomerHistory", HTML)
        self.assertNotIn("async function history(", HTML)

    def test_multi_line_orders_and_purchase_orders_render_as_groups(self):
        self.assertIn("o.items.map(item", HTML)
        self.assertIn("x.items.map(it", HTML)
        backend = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn('order.setdefault("items", []).append(item)', backend)
        self.assertIn('po.setdefault("items", []).append(item)', backend)

    def test_crm_counts_all_customers_and_operator_cannot_advance_orders(self):
        backend = (ROOT / "app.py").read_text(encoding="utf-8")
        crm_start = backend.index('@app.get("/api/crm/segments")')
        crm_end = backend.index('@app.get("/api/customers/', crm_start)
        self.assertIn("WITH customer_orders AS", backend[crm_start:crm_end])
        status_start = backend.index('def set_status(')
        status_end = backend.index('@app.get("/api/orders/{oid}/history")', status_start)
        self.assertIn('need(u, "store", "manager")', backend[status_start:status_end])
        self.assertNotIn('"operator"', backend[status_start:status_end])



if __name__ == "__main__":
    unittest.main(verbosity=2)
