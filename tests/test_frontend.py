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


if __name__ == "__main__":
    unittest.main(verbosity=2)
