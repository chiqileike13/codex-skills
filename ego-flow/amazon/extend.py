"""Incremental Amazon US support for an existing Ego reviews installation."""
from pathlib import Path
import sys
import argparse
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import install

ROOT = Path("D:/codex/git/build/ego-reviews")
LIVE = Path.home()/".codex/tools/live-cases/venv/Scripts/python.exe"
SKILLS = install.SKILLS


def change(s, old, new):
    if new in s:
        return s
    if s.count(old) != 1:
        raise ValueError(f"原程序变动，请核对 {old[:42]}")
    return s.replace(old, new)


def assets(s):
    s = change(s, "        raw=get(c,s,400000).decode()", """        raw=get(c,s,400000).decode()
        if urlsplit(s).netloc=='m.media-amazon.com':
            raw='\\n'.join(line for line in raw.splitlines()
                          if not line.startswith('#EXT-X-MEDIA:TYPE=SUBTITLES,'))""")
    s = change(s, "    p=urlsplit(u)", r"""    p=urlsplit(u)
    if (p.scheme=='https' and p.netloc=='m.media-amazon.com' and not p.query and not p.fragment
        and '..' not in p.path and re.fullmatch(r'/images/(?:I/|W/[^/]+/images/I/|S/vse-vms-transcoding-artifact-us-[a-z]+-\d-prod/)[a-zA-Z0-9_+./-]+\.(?:jpg|jpeg|png|webp|m3u8|ts)',p.path,re.I)):
        return u""")
    s = change(s, "    kind,u=asset", "    kind,u,*clock=asset")
    s = change(s, "                path,expected=hls(c,u,tmp)", """                path,expected=hls(c,u,tmp)
                if clock and (not clock[0] or abs(expected-clock[0])>1.1):
                    raise ValueError('买家视频与标注时长不匹配')""")
    s = change(s, "            for u in x.get('videos',[]):jobs[u]=", """            for u in x.get('videos',[]):
                if t['site']=='US':
                    jobs[u]=('full',u,x['duration'][u])
                    continue
                jobs[u]=""")
    s = change(s, "abs(expected-dur)>0.7",
               "abs(expected-dur)>(1.05 if clock else 0.7) or (clock and abs(clock[0]-dur)>1.05)")
    s = change(s, "path,'-map','0:v:0','-f','null'", "path,'-map','0:v:0','-map','0:a?','-f','null'")
    return change(s, "if not r.get('ok') and asset[0]=='full':",
                  "if not r.get('ok') and asset[0]=='full' and len(asset)==2:")


def reader(s):
    a = s.index(" if(u.site==='US'){")
    b = s.index(" await wait(p,()=>document.querySelector('article.ui-review", a)
    branch = """ if(u.site==='US'){
  await wait(p,()=>document.querySelector('#customerReviews,#customer-reviews_feature_div'),16000)
  await p.evaluate(()=>document.querySelector('#customerReviews,#customer-reviews_feature_div')?.scrollIntoView())
  await wait(p,()=>document.querySelector('[data-hook=mobley-review-content],[data-hook=review-body]')||
      /sign in to see customer reviews/i.test(document.querySelector('#customerReviews')?.innerText||''),20000)
  const result=await p.evaluate(amazonReviews,u.key)
  if(!result.block&&result.data.length){
    try{await amazonMediaText(p,result)}catch(e){
      if(/control|handoff|permission/i.test(String(e)))throw e
      result.note='媒体弹窗未完成'
    }
    if(result.data.some(x=>!x.body))result.reason='部分评价仅有媒体，未填充缺失正文'
  }
  return {...head,...result}
 }
"""
    marker = "// Amazon US customer reviews only."
    s = s[:a]+branch+s[b:]
    if marker in s:
        s = s[:s.index(marker)]
    return s.rstrip()+"\n\n"+(HERE/"reader.js").read_text("utf8").rstrip()+"\n"+(HERE/"modal.js").read_text("utf8").rstrip()+"\n"


def job(s):
    s = change(s, "('MLM','MLB') for u in urls", "('US','MLM','MLB') for u in urls")
    s = change(s, "当前仅开放美客多墨西哥与巴西站，其他站点未通过评论实测", "仅支持美国 Amazon 和美客多墨西哥、巴西商品详情")
    s = change(s, "folder,('MLM','MLB'))", "folder,('US','MLM','MLB'))")
    s = change(s, "            if uid in rows:continue", """            if t['site']=='US':
                uid=d['review_id']
            if uid in rows:continue""")
    return s


def runtime():
    result = {}
    for file, fn in [("assets.py",assets),("reviews.mjs",reader),("job.py",job)]:
        p = ROOT/file
        value = fn(p.read_text("utf8"))
        if file.endswith(".py"):
            compile(value,file,"exec")
        if value != fn(value):
            raise ValueError("不能重复部署 "+file)
        result[p] = value.encode()
    return result
