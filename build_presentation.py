"""Assemble and validate the exam deck (Python 3.10+, python-pptx).

The business slides come from Student 5's editable STUDENT_5_PRESENTATION.pptx
(company, competitors, 12-month plan) and are copied unchanged. Between the
competitor slide and the plan, the BI & AI lead's two slides are added in the
same style: the management dashboard KPIs and the four-week demand forecast.
Their numbers are read from data/bi_analysis.json and data/forecast*.json
(written by analysis.py and forecast.py), and --check verifies they still match.
The script never overwrites a different team presentation.
"""
import csv
import json
import argparse
import os
import re
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt, Emu

SOURCE = "STUDENT_5_PRESENTATION.pptx"
OUTPUT = "EXAM_PRESENTATION.pptx"
NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
PNS = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
TITLES = (
    "Qazaq Republic and its retail challenges",
    "How apparel retailers serve online shoppers",
    "12-month pilot plan and estimated costs",
)
REQUIRED = (
    ("Stock discrepancies", "Slow processing and unclear order status", "Weak retention and generic offers",
     "operating records are simulated", "Shointay Aigerim"),
    ("Qazaq Republic today", "LC Waikiki Kazakhstan", "Zara Kazakhstan", "Online shopping", "Loyalty",
     "Stock visibility", "Order tracking", "Personal offers", "automatic VIP discount at checkout"),
    ("1–2", "3–4", "5–6", "7–8", "9–10", "11", "12", "Four workshops",
     "Software development", "Hosting and maintenance", "Employee training", "Data migration",
     "Technical support", "Estimated cost"),
)
COSTS = (4800000, 450000, 150000, 120000, 60000, 370000)
TOTAL = 5950000

# BI & AI slides (Bakhramov Abdulaziz), inserted after the competitor slide.
BI_TITLES = (
    "Management dashboard: four KPIs tied to decisions",
    "AI demand forecast for the next four weeks",
)
BI_POSITION = 2          # zero-based: the BI slides become slides 3 and 4
EXAM_SLIDES = len(TITLES) + len(BI_TITLES)
DATA = Path(__file__).resolve().parent / "data"
NAVY, SUB, INK = RGBColor(0x17, 0x2A, 0x48), RGBColor(0x41, 0x56, 0x71), RGBColor(0x19, 0x2B, 0x45)
GRID, BAND, WHITE = RGBColor(0xD6, 0xE0, 0xED), RGBColor(0xF0, 0xF4, 0xFA), RGBColor(0xFF, 0xFF, 0xFF)
HIGHLIGHT, HIGHLIGHT_INK = RGBColor(0xFF, 0xE5, 0xCC), RGBColor(0x84, 0x3E, 0x06)
ORANGE, BLUE, GREEN, MUTED = RGBColor(0xE5, 0x76, 0x27), RGBColor(0x2C, 0x52, 0x94), RGBColor(0x25, 0x84, 0x57), RGBColor(0x68, 0x76, 0x8A)


def validate(path):
    """Check the OOXML package, required three slides, notes and budget."""
    try:
        with ZipFile(path) as deck:
            if deck.testzip() is not None:
                raise ValueError("Damaged PowerPoint archive")
            names = set(deck.namelist())
            slides = {n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)}
            if slides != {f"ppt/slides/slide{i}.xml" for i in range(1, 4)}:
                raise ValueError("Expected exactly the three Student 5 slides")
            presentation = ET.fromstring(deck.read("ppt/presentation.xml"))
            if len(presentation.findall(f"./{PNS}sldIdLst/{PNS}sldId")) != 3:
                raise ValueError("Expected exactly three presentation slide references")
            for n in names:
                if n.endswith((".xml", ".rels")):
                    ET.fromstring(deck.read(n))
            for i, (title, terms) in enumerate(zip(TITLES, REQUIRED), 1):
                root = ET.fromstring(deck.read(f"ppt/slides/slide{i}.xml"))
                content = " ".join(t.text or "" for t in root.iter(f"{NS}t"))
                for term in (title, *terms):
                    if term.casefold() not in content.casefold():
                        raise ValueError(f"Slide {i} is missing {term!r}")
                note = ET.fromstring(deck.read(f"ppt/notesSlides/notesSlide{i}.xml"))
                if not any((t.text or "").strip() for t in note.iter(f"{NS}t")):
                    raise ValueError(f"Slide {i} is missing speaker notes")
            # Check the amounts in the actual cost table, in order, not just
            # occurrences of the numbers elsewhere on the slide.
            tables = root.findall(f".//{NS}tbl")
            budget = tables[-1]
            amounts = []
            for row in budget.findall(f"./{NS}tr")[1:]:
                cell = row.findall(f"./{NS}tc")[-1]
                value = "".join(t.text or "" for t in cell.iter(f"{NS}t"))
                amounts.append(int(value.replace(",", "").strip()))
            if tuple(amounts) != (*COSTS, TOTAL) or sum(amounts[:-1]) != amounts[-1]:
                raise ValueError("Budget table does not match the documented estimate")
    except (BadZipFile, KeyError, ET.ParseError, IndexError) as exc:
        raise ValueError(f"Invalid or incomplete Student 5 PowerPoint: {path}") from exc


def load_bi_data(data=DATA):
    """Numbers for the BI & AI slides, from the files analysis.py and forecast.py write."""
    try:
        bi = json.loads((data / "bi_analysis.json").read_text(encoding="utf-8"))
        fc = json.loads((data / "forecast.json").read_text(encoding="utf-8"))
        with open(data / "forecast_next4.csv", newline="", encoding="utf-8") as f:
            next4 = list(csv.DictReader(f))
        with open(data / "weekly_units_by_category.csv", newline="", encoding="utf-8") as f:
            weekly = list(csv.DictReader(f))
    except (OSError, ValueError) as exc:
        raise ValueError("BI/AI data missing: run python analysis.py and python forecast.py first") from exc
    cats = [c for c in weekly[0] if c != "week"]
    weeks = sorted({r["week_start"] for r in next4})
    last4 = {c: sum(float(r[c]) for r in weekly[-4:]) for c in cats}
    f4 = {c: sum(int(r["forecast_units"]) for r in next4 if r["category"] == c) for c in cats}
    trend = {c: 100 * (f4[c] - last4[c]) / last4[c] for c in cats if last4[c]}
    k, g = bi["kpi_12m"], bi["kpi_growth_pct"]
    return {
        "bi": bi, "fc": fc, "k": k, "g": g,
        "months": bi["monthly"][-12:],
        "hist": [(r["week"][:10], sum(float(r[c]) for c in cats)) for r in weekly[-8:]],
        "weeks": weeks,
        "fc_total": [sum(int(r["forecast_units"]) for r in next4 if r["week_start"] == w) for w in weeks],
        "trend": dict(sorted(trend.items(), key=lambda kv: -kv[1])),
        # Strings that must appear on the slides; --check compares them with the current data.
        "required": (
            (f"{k['total_revenue'] / 1e6:.1f}M ₸", f"{k['total_orders']:,}", f"{k['average_order_value']:,} ₸",
             f"{k['low_stock_products']} of {k['catalogue_products']}"),
            (f"{sum(int(r['forecast_units']) for r in next4)} units", f"{fc['improvement_h1_4']}%",
             f"{fc['wape_model_h1_4']}%"),
        ),
    }


def _run(paragraph, value, size, color, bold=False):
    run = paragraph.add_run()
    run.text = value
    run.font.name, run.font.size, run.font.bold = "Arial", Pt(size), bold
    run.font.color.rgb = color
    return run


def _textbox(slide, x, y, w, h, value, size, color, bold=False, name=None):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        box.name = name
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    paragraph = tf.paragraphs[0]
    for part in value if isinstance(value, list) else [(value, bold)]:
        _run(paragraph, part[0], size, color, part[1])
    return box


def _header(slide, title, subtitle):
    """Title and subtitle in the business-review layout, styled like Student 5's light slides."""
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = WHITE
    for idx, value, size, color, bold in ((0, title, 34.5, NAVY, True), (1, subtitle, 18, SUB, False)):
        tf = slide.placeholders[idx].text_frame
        tf.text = ""
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = MSO_ANCHOR.TOP
        tf.paragraphs[0].alignment = PP_ALIGN.LEFT
        _run(tf.paragraphs[0], value, size, color, bold)


def _table(slide, x, y, widths, rows, row_h, highlight=()):
    """Navy header, banded rows and thin grid lines, matching the plan slide's tables."""
    shape = slide.shapes.add_table(len(rows), len(widths), Inches(x), Inches(y),
                                   Inches(sum(widths)), Inches(0.5 + row_h * (len(rows) - 1)))
    table = shape.table
    tbl_pr = shape._element.graphic.graphicData.tbl.tblPr
    for attr in ("firstRow", "bandRow"):
        tbl_pr.set(attr, "0")
    for i, w in enumerate(widths):
        table.columns[i].width = Inches(w)
    for r, row in enumerate(rows):
        table.rows[r].height = Inches(0.5 if r == 0 else row_h)
        for c, value in enumerate(row):
            cell = table.cell(r, c)
            cell.margin_left = cell.margin_right = Emu(133350)
            cell.margin_top = cell.margin_bottom = Emu(57150)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if r == 0 else HIGHLIGHT if r in highlight else BAND if r % 2 else WHITE
            tf = cell.text_frame
            tf.text = ""
            tf.word_wrap = True
            for p_i, line in enumerate(value if isinstance(value, list) else [(value, None, None, None)]):
                paragraph = tf.paragraphs[0] if p_i == 0 else tf.add_paragraph()
                text, size, color, bold = line
                if r == 0:
                    size, color, bold = 16.5, WHITE, True
                elif r in highlight and color is None:
                    color = HIGHLIGHT_INK
                _run(paragraph, text, size or 15, color or INK, c == 0 if bold is None else bold)
            tc_pr = cell._tc.get_or_add_tcPr()
            for edge in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
                line = tc_pr.find(edge.replace("a:", "{http://schemas.openxmlformats.org/drawingml/2006/main}"))
                if line is None:
                    line = tc_pr.makeelement(edge.replace("a:", "{http://schemas.openxmlformats.org/drawingml/2006/main}"), {})
                    tc_pr.insert(0, line)
                line.set("w", "9525")
                fill = line.makeelement("{http://schemas.openxmlformats.org/drawingml/2006/main}solidFill", {})
                clr = fill.makeelement("{http://schemas.openxmlformats.org/drawingml/2006/main}srgbClr", {"val": "D6E0ED"})
                fill.append(clr)
                line.append(fill)
    return shape


def _style_chart(chart, legend=False):
    chart.font.name, chart.font.size = "Arial", Pt(12)
    chart.font.color.rgb = SUB
    chart.has_title = False
    chart.has_legend = legend
    if legend:
        chart.legend.position = XL_LEGEND_POSITION.TOP
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(12)
        chart.legend.font.color.rgb = INK
    va = chart.value_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = GRID
    va.format.line.fill.background()
    va.tick_labels.font.size = Pt(11)
    ca = chart.category_axis
    ca.format.line.color.rgb = GRID
    ca.tick_labels.font.size = Pt(11)
    ca.has_major_gridlines = False


def _bi_slides(prs, d):
    layout = next(l for l in prs.slide_layouts if l.name == "Qazaq Republic business review")
    author = ("Bakhramov Abdulaziz, BI & AI", True)

    # Slide 3: management dashboard
    s = prs.slides.add_slide(layout)
    k, g, bi = d["k"], d["g"], d["bi"]
    _header(s, BI_TITLES[0], "Live from the shared SQLite database: a paid order appears within 10 seconds")
    up = lambda v: (f"{v:+.1f}% vs last year", 13, GREEN, False)
    rows = [
        ("KPI", "Report year", "Decision it supports"),
        ("Total revenue", [(f"{k['total_revenue'] / 1e6:.1f}M ₸", 16.5, NAVY, True), up(g["total_revenue"])],
         "Financial performance against plan and last year"),
        ("Total orders", [(f"{k['total_orders']:,}", 16.5, NAVY, True), up(g["total_orders"])],
         "Business activity: staffing and fulfilment capacity"),
        ("Average order value", [(f"{k['average_order_value']:,} ₸", 16.5, NAVY, True), up(g["average_order_value"])],
         "Almost flat: test bundles and delivery thresholds"),
        ("Low-stock products", [(f"{k['low_stock_products']} of {k['catalogue_products']}", 16.5, NAVY, True),
                                (f"{k['empty_positions']} positions empty", 13, MUTED, False)],
         "Replenish the empty store positions first"),
    ]
    _table(s, 0.57, 1.9, (2.35, 2.1, 3.0), rows, 0.9).name = "KPI table"
    _textbox(s, 8.3, 1.9, 4.46, 0.35, "Revenue per month, M ₸", 16.5, NAVY, True)
    months = d["months"]
    cd = CategoryChartData()
    cd.categories = [m["month"][5:7] + "." + m["month"][2:4] for m in months]
    cd.add_series("Revenue, M ₸", [round(m["revenue"] / 1e6, 1) for m in months])
    frame = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(8.2), Inches(2.3), Inches(4.56), Inches(3.9), cd)
    frame.name = "Revenue chart"
    ch = frame.chart
    _style_chart(ch)
    ch.plots[0].gap_width = 45
    ch.plots[0].series[0].format.fill.solid()
    ch.plots[0].series[0].format.fill.fore_color.rgb = BLUE
    ch.category_axis.tick_labels.font.size = Pt(9)
    last = ch.plots[0].series[0].points[len(months) - 1]
    last.format.fill.solid()
    last.format.fill.fore_color.rgb = ORANGE
    last.data_label.position = XL_LABEL_POSITION.OUTSIDE_END
    r = last.data_label.text_frame.paragraphs[0].add_run()
    r.text = f"{months[-1]['revenue'] / 1e6:.1f}"
    r.font.size, r.font.bold, r.font.color.rgb = Pt(12), True, NAVY
    top = bi["categories"][0]
    _textbox(s, 0.57, 6.32, 12.19, 0.54,
             f"{top['category']} brings {top['share_pct']}% of revenue; demand peaks in November–December.",
             18, NAVY, True, "Key insight")
    _textbox(s, 0.57, 7.02, 12.19, 0.29, [author, (
        " · Report year 01.12.2025–30.11.2026 vs the previous 12 months. Completed sale = paid, non-cancelled "
        "order. All records are simulated.", False)], 10.5, SUB, name="Source")
    s.notes_slide.notes_text_frame.text = (
        "The dashboard calculates four KPIs straight from the shared SQLite database, and each KPI supports a decision. "
        "Total revenue and total orders evaluate financial performance and business activity. Average order value guides "
        "pricing and promotions: it is almost flat, so growth comes from more customers, not bigger baskets. Low-stock "
        "products tell the manager what to replenish first. The dashboard opens on the same report year as this slide and "
        "refreshes every 10 seconds, so the order paid in the demo appears without reloading. Reporting shows what already "
        "happened; the next slide shows what is likely to happen.")

    # Slide 4: AI forecast
    s = prs.slides.add_slide(layout)
    fc, trend = d["fc"], d["trend"]
    total = sum(d["fc_total"])
    _header(s, BI_TITLES[1], f"Ridge regression on {fc['weeks']} weeks of order history forecasts {total} units")
    _textbox(s, 0.57, 1.9, 6.9, 0.35, "Total weekly units: actual and AI forecast", 16.5, NAVY, True)
    day = lambda v: v[8:10] + "." + v[5:7]
    hist, fct = d["hist"], d["fc_total"]
    cd = CategoryChartData()
    cd.categories = [day(w) for w, _ in hist] + [day(w) for w in d["weeks"]]
    cd.add_series("Actual", [round(v) for _, v in hist] + [None] * len(fct))
    cd.add_series("AI forecast", [None] * (len(hist) - 1) + [round(hist[-1][1])] + fct)
    frame = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(0.5), Inches(2.3), Inches(7.0), Inches(3.9), cd)
    frame.name = "Forecast chart"
    ch = frame.chart
    _style_chart(ch, legend=True)
    ch.value_axis.minimum_scale = 0
    for series, color in zip(ch.plots[0].series, (NAVY, ORANGE)):
        series.format.line.color.rgb = color
        series.format.line.width = Pt(2.25)
        series.smooth = False
        series.marker.style = XL_MARKER_STYLE.CIRCLE
        series.marker.size = 7
        series.marker.format.fill.solid()
        series.marker.format.fill.fore_color.rgb = color
        series.marker.format.line.color.rgb = color
    ch.plots[0].series[1].format.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    ch.plots[0].series[1].points[len(hist) - 1].marker.style = XL_MARKER_STYLE.NONE   # bridge = last actual week
    label = ch.plots[0].series[1].points[len(hist) + len(fct) - 1].data_label
    label.position = XL_LABEL_POSITION.ABOVE
    r = label.text_frame.paragraphs[0].add_run()
    r.text = str(fct[-1])
    r.font.size, r.font.bold, r.font.color.rgb = Pt(12), True, ORANGE
    action = lambda t: "Prepare extra stock" if t >= 10 else "Slow purchasing" if t <= -10 else "Maintain plan"
    rows = [("Category", "Trend", "Action")] + [(c, f"{t:+.1f}%", action(t)) for c, t in trend.items()]
    rising = [i + 1 for i, t in enumerate(trend.values()) if t >= 10]
    _table(s, 7.6, 1.9, (1.65, 1.2, 2.31), rows, 0.62, highlight=rising).name = "Purchasing table"
    _textbox(s, 0.57, 6.32, 12.19, 0.54,
             f"Validated on {fc['test_weeks']} hidden weeks: {fc['improvement_h1_4']}% lower error than "
             f"\u201csame as last week\u201d; typical error (WAPE) {fc['wape_model_h1_4']}%.", 18, NAVY, True, "Validation")
    _textbox(s, 0.57, 7.02, 12.19, 0.29, [author, (
        " · Trend = forecast vs the last 4 weeks. The manager approves every purchase order. "
        "A forecast is an estimate, not a guarantee.", False)], 10.5, SUB, name="Source")
    s.notes_slide.notes_text_frame.text = (
        "Reporting tells us what already happened; forecasting tells us what is likely to happen, so purchasing can start "
        "before demand arrives. The model uses only our own order history: units per category per week, the last weeks, "
        "the four-week average, the same week last year and the season. It turns the forecast into a purchasing action: "
        "prepare extra stock for the categories where demand is expected to rise. On eight hidden weeks its error was about "
        "16% lower than repeating last week. A forecast is not a guarantee: promotions, weather or competitors can change "
        "demand, so the manager reviews it weekly and approves every purchase order.")

    # Move the two new slides (added last) to positions 3 and 4.
    ids = prs.slides._sldIdLst
    for offset, el in enumerate(list(ids)[-len(BI_TITLES):]):
        ids.remove(el)
        ids.insert(BI_POSITION + offset, el)


def _slide_text(slide):
    content = [t.text or "" for t in slide._element.iter(f"{NS}t")]
    notes = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""
    return content, notes


def _is_assembled(path):
    try:
        prs = Presentation(path)
        return len(prs.slides) == EXAM_SLIDES and prs.slides[BI_POSITION].shapes.title.text == BI_TITLES[0]
    except Exception:
        return False


def validate_exam(path, source):
    """The exam deck = Student 5's three slides unchanged + the two BI & AI slides with current numbers."""
    try:
        with ZipFile(path) as deck:
            if deck.testzip() is not None:
                raise ValueError("Damaged PowerPoint archive")
            for n in deck.namelist():
                if n.endswith((".xml", ".rels")):
                    ET.fromstring(deck.read(n))
        exam, src = Presentation(path), Presentation(source)
    except (BadZipFile, KeyError, ET.ParseError, OSError) as exc:
        raise ValueError(f"Invalid exam PowerPoint: {path}") from exc
    except Exception as exc:  # python-pptx raises several package errors
        raise ValueError(f"Invalid exam PowerPoint: {path}") from exc
    if len(exam.slides) != EXAM_SLIDES:
        raise ValueError(f"Expected {EXAM_SLIDES} slides in {OUTPUT}")
    business = [i for i in range(EXAM_SLIDES) if not BI_POSITION <= i < BI_POSITION + len(BI_TITLES)]
    for i, j in zip(business, range(len(TITLES))):
        if _slide_text(exam.slides[i]) != _slide_text(src.slides[j]):
            raise ValueError(f"Slide {i + 1} differs from {SOURCE} slide {j + 1}: rebuild the exam deck")
    data = load_bi_data()
    for n, (title, required) in enumerate(zip(BI_TITLES, data["required"])):
        slide = exam.slides[BI_POSITION + n]
        content, notes = _slide_text(slide)
        text_all = " ".join(content)
        for chart in (sh.chart for sh in slide.shapes if sh.has_chart):
            text_all += " " + " ".join(str(v) for p in chart.plots for s in p.series for v in s.values)
        if slide.shapes.title.text != title or not notes.strip():
            raise ValueError(f"Slide {BI_POSITION + n + 1} must be the BI/AI slide {title!r} with speaker notes")
        for term in required:
            if term not in text_all:
                raise ValueError(f"Slide {BI_POSITION + n + 1} is missing {term!r}; rerun analysis.py/forecast.py and rebuild")


def assemble(source, target):
    prs = Presentation(source)
    _bi_slides(prs, load_bi_data())
    prs.core_properties.subject = "Company, competitors, BI dashboard, AI forecast and 12-month pilot plan"
    prs.save(target)


def build(root, check=False):
    source, target = root / SOURCE, root / OUTPUT
    validate(source)
    if target.exists():
        if not _is_assembled(target):
            # A valid but different deck may be another team presentation.
            # Never replace it silently.
            raise ValueError(f"{OUTPUT} is not the assembled exam deck. Back up and rename it before assembling.")
        if check:
            validate_exam(target, source)
            print(f"PASS: {OUTPUT} = Student 5 slides unchanged + BI & AI slides with current data; notes verified.")
            return
    elif check:
        raise ValueError(f"{OUTPUT} is missing. Run the builder first.")
    with tempfile.NamedTemporaryFile(dir=root, suffix=".pptx", delete=False) as out:
        temp = Path(out.name)
    try:
        assemble(source, temp)
        validate_exam(temp, source)
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    print(f"BUILT: {target.name} ({EXAM_SLIDES} slides with speaker notes)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate only; never write")
    args = parser.parse_args()
    try:
        build(Path(__file__).resolve().parent, check=args.check)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"ERROR: {exc}\n")


if __name__ == "__main__":
    main()
