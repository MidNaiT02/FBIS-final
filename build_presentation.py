"""Assemble and validate the standalone Student 5 exam deck (Python 3.10+).

The final team archive supplied a three-slide business deck, which Student 5
coordinates. The editable revision is STUDENT_5_PRESENTATION.pptx. This
script publishes the revised source under the required exam filename.
It never overwrites a different team presentation.
"""
import argparse
import os
import re
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile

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


def build(root, check=False):
    source, target = root / SOURCE, root / OUTPUT
    validate(source)
    if target.exists():
        if target.read_bytes() == source.read_bytes():
            print("PASS: exam deck matches editable source; three slides and notes verified.")
            return
        # A valid but different deck may be the merged team presentation.
        # Never replace it silently, even if it has just three slides.
        raise ValueError(f"{OUTPUT} differs from {SOURCE}. Back up and rename the existing exam deck before assembling.")
    if check:
        raise ValueError(f"{OUTPUT} is missing. Run the builder first.")
    with tempfile.NamedTemporaryFile(dir=root, suffix=".pptx", delete=False) as out:
        temp = Path(out.name)
        out.write(source.read_bytes())
    try:
        validate(temp)
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    print(f"BUILT: {target.name} (three slides with speaker notes)")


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
