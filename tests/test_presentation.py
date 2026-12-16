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
        self.assertEqual((self.root / builder.SOURCE).read_bytes(), (self.root / builder.OUTPUT).read_bytes())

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
