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

    def test_spanish_accessories(self):
        a = flow.analyze({"texts": ["Mejor no pudo ser", "No vienen las correas", "Fataron las correas"]})
        self.assertFalse(a["rows"][0]["possible_concern"])
        self.assertEqual(a["topics"]["配件与清单"], 2)
        self.assertEqual(a["topics"]["破损或缺件线索"], 2)

    def test_stand_requires_evidence(self):
        a = flow.analyze({"texts": ["El soporte ajustable es genial"]})
        for desc, expected in [("", False), ("Sin soporte ajustable", False),
                               ("El soporte ajustable te permite colocar tu tableta", True)]:
            v = chain.evaluate(dict(self.p, description=desc), a)
            self.assertEqual("stand" in {x["key"] for x in v["claims"]}, expected)

    def test_selected_photo(self):
        p = dict(self.p, images=["b", "a"], image_sha256=["2"*64, "1"*64])
        self.assertEqual(chain.selected_photo(p, "stand", {"stand": "1"*64}), "a")
        with self.assertRaises(ValueError):
            chain.selected_photo(p, "stand", {"stand": "3"*64})
        self.assertIsNone(chain.selected_photo(p, "stand", {}))
