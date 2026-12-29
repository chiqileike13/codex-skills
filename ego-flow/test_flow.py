"""Local regression examples. No browser or shop access."""
import unittest
from pathlib import Path
import sys

sys.path.append(str(Path("D:/codex/git/build/flow-unified")))
import chain
import flow


class Cases(unittest.TestCase):
    def setUp(self):
        self.p = dict(id="demo", site_id="MLB", title="Capa TPU", variant="Preto",
                      currency_id="BRL", permalink="https://example.org/demo")

    def test_black_tpu(self):
        a = chain.analyze({"texts": []})
        v = chain.evaluate(self.p, a)
        s = flow.script(self.p, v)
        self.assertTrue(s["shots"])
        self.assertTrue({x["claim"] for x in s["shots"]} <= {"black", "tpu", "case"})
        self.assertNotIn("透明", str(s))

    def test_negative_context(self):
        a = flow.analyze({"texts": ["Perfect fit. Defective pen.", "Fits perfectly. Does not close."]})
        self.assertFalse(any(x["explicit_good_fit"] for x in a["rows"]))
        self.assertTrue(all(x["possible_concern"] for x in a["rows"]))

    def test_dedup_and_empty(self):
        a = flow.analyze({"texts": ["Encaixe perfeito", " Encaixe  perfeito ", ""]})
        self.assertEqual(a["count"], 1)
        self.assertTrue(a["rows"][0]["explicit_good_fit"])
        self.assertEqual(flow.analyze({"texts": []})["count"], 0)
