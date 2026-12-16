"""Five-person presentation regression tests using disposable project copies."""
import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
import build_presentation as builder

class PresentationTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        project=Path(__file__).resolve().parents[1]
        (self.root/'presentation_assets').mkdir(); (self.root/'data').mkdir()
        shutil.copyfile(project/builder.TEMPLATE,self.root/builder.TEMPLATE)
        for name in ('qazaq_republic.db','bi_analysis.json','forecast.json','forecast_next4.csv','weekly_units_by_category.csv'):
            shutil.copyfile(project/'data'/name,self.root/'data'/name)
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_build_and_check(self):
        with self.assertRaises(ValueError): builder.build(self.root,check=True)
        builder.build(self.root); builder.build(self.root,check=True)
        text,notes=builder.deck_contents(self.root/builder.OUTPUT)
        self.assertEqual(len(text),5); self.assertEqual(len(notes),5)
        for i,(owner,title) in enumerate(zip(builder.OWNERS,builder.TITLES)):
            self.assertIn(owner,text[i]); self.assertIn(title,text[i]); self.assertTrue(all(x not in text[i] for x in builder.OWNERS if x!=owner))
        self.assertEqual(builder.TOTAL,5950000)
        self.assertIn('LOYAL10',text[4]); self.assertIn('5,950,000',notes[4]); self.assertIn('1,150,000',notes[4])
        builder.build(self.root); builder.build(self.root,check=True)
        self.assertEqual(len(list(self.root.glob('*.pptx'))),1)

    def test_stale_bi_numbers_rejected_and_rebuilt(self):
        builder.build(self.root)
        p=self.root/'data/bi_analysis.json'; d=json.loads(p.read_text()); d['kpi_12m']['total_revenue']=999900000; p.write_text(json.dumps(d))
        with self.assertRaisesRegex(ValueError,'snapshot is stale'): builder.build(self.root,check=True)
        builder.build(self.root); builder.build(self.root,check=True)

    def test_conflict_not_overwritten(self):
        target=self.root/builder.OUTPUT; target.write_bytes(b'existing team presentation')
        for check in (True,False):
            with self.assertRaises(ValueError): builder.build(self.root,check)
        self.assertEqual(target.read_bytes(),b'existing team presentation')

    def test_invalid_template(self):
        (self.root/builder.TEMPLATE).write_bytes(b'not a zip')
        with self.assertRaises((ValueError,builder.BadZipFile)): builder.build(self.root)
        self.assertFalse((self.root/builder.OUTPUT).exists())

    def test_submitted_deck(self):
        project=Path(__file__).resolve().parents[1]
        builder.validate_exam(project/builder.OUTPUT,project/'data')

if __name__=='__main__': unittest.main(verbosity=2)
