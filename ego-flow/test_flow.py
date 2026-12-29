"""Local regression examples. No browser or shop access."""
import unittest
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.append(str(Path("D:/codex/git/build/flow-unified")))
import chain
import flow
import install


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

    def test_pair_scopes(self):
        p = dict(self.p, catalog_product_id="MLB123", observed="2026-01-01T10:00:00Z")
        r = dict(site="MLB", source=p["permalink"], product="MLB123",
                 observed="2026-01-01T10:01:00Z", group_id="different")
        flow.validate_pair(p, r)
        for change in (dict(source="wrong"), dict(site="MLM"), dict(product="demo"),
                       dict(observed="2025-12-31T10:00:00Z"), dict(observed="2026-01-01T09:00:00Z")):
            with self.assertRaises(ValueError):
                flow.validate_pair(p, dict(r, **change))

    def test_shared_reviews_are_not_variant_claims(self):
        group = dict(cards={"r":dict(body="Perfect fit", stars="1")}, assets={},
                     source=dict(observed="2026-01-01T10:01:00Z"))
        d = flow.draft_one(self.p, group)
        self.assertEqual(d["check_low_stars"], ["r"])
        self.assertNotIn("fit", [x["claim"] for x in d["copy"]["shots"]])
        self.assertEqual(d["analysis"]["rows"][0]["review_ids"], ["r"])
        self.assertIsNone(flow.draft_one(self.p, None)["analysis"]["observed"])

    def test_rerun(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/"test.json"
            self.assertTrue(flow.save(path, {"items":[1]}))
            self.assertFalse(flow.save(path, {"items":[1]}))
            path.write_bytes(b"interrupted")
            self.assertTrue(flow.save(path, {"items":[1]}))
            with self.assertRaises(ValueError):
                flow.save(path, {"value": float("nan")})
            self.assertEqual(chain.read(path.parent, path.name), {"items":[1]})

    def test_bad_ids(self):
        for key in ("", "../", "not-a-job"):
            with self.assertRaises(ValueError):
                flow.draft(key, None)
            with self.assertRaises(ValueError):
                flow.audit(key)

    def test_keep_other_skill_blocks(self):
        src = b"---\nname: demo\ndescription: demo\n---\n# Demo\n\n<!-- other -->\n## Tools\n"
        out = install.integrate(src, "## Test", " add")
        self.assertIn(b"<!-- other -->\n## Tools", out)
        self.assertEqual(out, install.integrate(out, "## Test", " add"))
        self.assertEqual(out.count(b"demo add"), 1)

    def test_partial_install_rollback(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            name = root/"SKILL.md"
            source = b"---\nname: demo\n---\n# Demo\n## Old\nkeep me\n"
            name.write_bytes(source)
            out = install.integrate(source, "## Test")
            self.assertIn(b"keep me", out)
            self.assertEqual(out, install.integrate(out, "## Test"))
            bad = root/"block"
            bad.write_bytes(b"occupied")
            with self.assertRaises(OSError):
                install.apply({name:out, bad/"new":b"x"}, root)
            self.assertEqual(name.read_bytes(), source)

    def test_backup_restore(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            md, new = root/"SKILL.md", root/"flow.py"
            md.write_bytes(b"prior")
            with patch.object(install, "BACKUPS", root), patch.object(install, "SKILLS", root):
                point = install.apply({md:b"new",new:b"x"},root)
                self.assertEqual(install.apply({md:b"new",new:b"x"},root)["changed"],0)
                with patch.object(install, "apply", side_effect=lambda edits, fn=install.apply:fn(edits,root)):
                    install.rollback(Path(point["backup"]))
                self.assertEqual(md.read_bytes(), b"prior")
                self.assertFalse(new.exists())
