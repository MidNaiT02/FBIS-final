"""Build and protection tests, on disposable copies only."""
import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path
import build_presentation as builder


class PresentationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        source = Path(__file__).resolve().parents[1] / builder.SOURCE
        shutil.copyfile(source, self.root / builder.SOURCE)
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_build_and_check(self):
        with self.assertRaises(ValueError):
            builder.build(self.root, check=True)
        builder.build(self.root)
        builder.build(self.root, check=True)
        # Student 5's slides are copied unchanged; the BI & AI slides sit between competitors and the plan.
        exam = builder.Presentation(self.root / builder.OUTPUT)
        source = builder.Presentation(self.root / builder.SOURCE)
        titles = [s.shapes.title.text for s in exam.slides]
        self.assertEqual(titles, [*builder.TITLES[:2], *builder.BI_TITLES, builder.TITLES[2]])
        for i, j in ((0, 0), (1, 1), (4, 2)):
            self.assertEqual(builder._slide_text(exam.slides[i]), builder._slide_text(source.slides[j]))
        builder.build(self.root)   # rebuilding its own assembled deck is allowed

    def test_stale_bi_numbers_rejected(self):
        builder.build(self.root)
        real = builder.load_bi_data
        def stale():
            data = real()
            data["required"] = (("999.9M ₸",), data["required"][1])
            return data
        builder.load_bi_data = stale
        try:
            with self.assertRaises(ValueError):
                builder.build(self.root, check=True)
        finally:
            builder.load_bi_data = real

    def test_conflict_not_overwritten(self):
        target = self.root / builder.OUTPUT
        target.write_bytes(b'existing team presentation')
        for check in (True, False):
            with self.assertRaises(ValueError):
                builder.build(self.root, check)
        self.assertEqual(target.read_bytes(), b'existing team presentation')

    def test_invalid_source(self):
        (self.root / builder.SOURCE).write_bytes(b'not a pptx')
        with self.assertRaises(ValueError):
            builder.build(self.root)
        self.assertFalse((self.root / builder.OUTPUT).exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
