"""No browser, network or write to the live data area."""
import sys
import unittest
from pathlib import Path
import json
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import extend
import node
sys.path.insert(0,str(extend.ROOT))
import assets
import job


def need(ok, message):
    if not ok:
        raise ValueError(message)


class Amazon(unittest.TestCase):
    def test_native_input(self):
        url = "https://www.amazon.com/dp/B000000001"
        self.assertEqual(job.inputs([url]), [url])
        for links in ([],[url,url.replace("amazon.com","other.example")]):
            with self.assertRaises(ValueError):
                job.inputs(links)

    def test_media_filter(self):
        url="https://m.media-amazon.com/images/I/1234+abcd.jpg"
        self.assertEqual(assets.check(url),url)
        for item in [url+"?private=1",url.replace(".com",".com.invalid"),
                     url.replace("/I/","/I/../"),url.replace("https:","http:"),url+".html"]:
            with self.assertRaises(ValueError):
                assets.check(item)

    def test_do_not_treat_encrypted_or_separate_tracks_as_plain(self):
        from unittest.mock import patch
        for tag in ("#EXT-X-KEY:METHOD=AES-128","#EXT-X-MEDIA:TYPE=AUDIO"):
            with patch.object(assets,"get",return_value=("#EXTM3U\n"+tag).encode()):
                with self.assertRaisesRegex(ValueError,"受保护"):
                    assets.hls(None,"https://m.media-amazon.com/images/S/template.m3u8",None)

    def test_unchanged_meli(self):
        before="https://http2.mlstatic.com/x.webp"
        video="https://video-static-clips.mms.mlstatic.com/v.mp4"
        got=assets.plan([dict(site="MLB",data=[dict(urls=[before],videos=[video])])])
        self.assertEqual(got,{before:("photo",before),video:("preview",video)})

    def test_workbench_check(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)
            cfg=dict(text="https://www.amazon.com/dp/B000000001?ref=abc",file="")
            state=dict(flow="review",id=path.name,config=cfg)
            ctx=dict(read=lambda p:state,save=lambda p,v:p.write_text(json.dumps(v)),
                     need=need,result=lambda *a:None,out=path/"n1-1")
            ctx["out"].mkdir()
            self.assertTrue(node.collect(ctx,0))
            self.assertEqual(json.loads((ctx["out"]/"targets.json").read_text()),["https://www.amazon.com/dp/B000000001"])
            cfg["text"]="https://www.amazon.com.example/dp/B000000001"
            with self.assertRaises(ValueError):
                node.collect(ctx,0)
            cfg["file"]="offline.csv"
            self.assertFalse(node.collect(ctx,0))

    def test_incremental(self):
        for path, data in extend.runtime().items():
            self.assertEqual(path.read_bytes(), data)


if __name__ == "__main__":
    unittest.main()
