"""Incremental Amazon US support for an existing Ego reviews installation."""
from pathlib import Path
import sys
import argparse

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
    s = change(s,"const task=await createTaskSpace(space)",
               "const task=typeof resumeReview!=='undefined'&&resumeReview?await takeOverTaskSpace(space):await createTaskSpace(space)")
    s = change(s," await p.goto(u.url,{waitUntil:'commit',timeout:30000})",
               " if(typeof resumeReview==='undefined'||!resumeReview)await p.goto(u.url,{waitUntil:'commit',timeout:30000})")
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
    s = change(s, 'await Promise.all(sites.map', 'let signIn=false\nawait Promise.all(sites.map')
    s = change(s, "stop=!!row.block}", "stop=!!row.block;if(row.block&&site==='US')signIn=true}")
    s = change(s, "console.log('DONE')", "if(signIn){await task.handOff();console.log('HANDOFF')}\nconsole.log('DONE')")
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


def capture(s):
    s=change(s,"    js=folder/'run.mjs'", """    resume=os.environ.get('EGO_REVIEW_RESUME_SPACE','')
    if resume:
        if len(targets)!=1 or targets[0]['site']!='US' or not re.fullmatch('reviews-[0-9a-f]{12}',resume):
            raise ValueError('请核对交接空间与商品')
        space=resume
    js=folder/'run.mjs'""")
    s=change(s,"js.write_text('const space='", "js.write_text('const resumeReview='+json.dumps(bool(resume))+';const space='")
    s = change(s,"    found={}","    found={}; handed=False")
    s = change(s,"60+85*len(urls))","60+85*len(urls)+80*sum(t['site']=='US' for t in targets))\n        handed='HANDOFF' in r.stdout.splitlines()")
    s = change(s,"            close=cli(", "            if handed:\n                (folder/'check-tabs.txt').write_text(space)\n            else:\n                close=cli(")
    return change(s,"            if 'CLOSED' not in close.stdout", "            if not handed and 'CLOSED' not in close.stdout")


def runtime():
    result = {}
    for file, fn in [("assets.py",assets),("reviews.mjs",reader),("job.py",job),("capture.py",capture)]:
        p = ROOT/file
        value = fn(p.read_text("utf8"))
        if file.endswith(".py"):
            compile(value,file,"exec")
        if value != fn(value):
            raise ValueError("不能重复部署 "+file)
        result[p] = value.encode()
    return result

def documents():
    f = ROOT.parent/"flow-unified/studio.js"
    s = f.read_text("utf8")
    s = s.replace("['获取买家评价',15687]", "['Amazon 美国站与美客多买家评价',15687]")
    s = s.replace("['买家评价采集',15687]", "['Amazon / 美客多评价与实拍',15687]")
    s = s.replace("links:[],tools:['商品资料与原图'", "links:[['买家评价与实拍',15687]],tools:['商品资料与原图'")
    panel = ROOT/"panel.html"
    html = panel.read_text("utf8").replace("粘贴商品链接，不需要登录信息", "在此粘贴美客多商品链接")
    if "15693/#review" not in html and "Amazon 读取商品页顶部" not in html:
        html=change(html,'<textarea id="links"', '<p>Amazon 读取商品页顶部买家评价和买家媒体。仅有媒体的卡片不计入正文。若提示登录或验证，请在 Ego Lite 完成后只重试缺项。TikTok Shop 尚未接入。</p>\n<textarea id="links"')

    s=s.replace("['Amazon 美国站与美客多买家评价',15687]","['美客多批采',15687]").replace("['Amazon / 美客多评价与实拍',15687]","['Amazon 评价与实拍',15693,'#review'],['美客多评价',15687]").replace("['买家评价与实拍',15687]","['买家评价与实拍',15693,'#review']")
    s=s.replace("review:{desc:'检查已有评论文件，标出缺少的字段、重复评论或异常评分。',label:'评论文件',hint:'使用 Ego 导出的 reviews.csv，或 Vibe Seller 格式的商品 JSON。',",
             "review:{desc:'用 Ego Lite 采集美国站买家正文、照片与完整视频，或检查已有评论文件。',label:'Amazon 商品链接或质检文件',placeholder:'https://www.amazon.com/dp/…',hint:'单次一条 Amazon US 详情链接，先在 Ego Lite 登录。上传 CSV 或 JSON 则仅做离线质检。',")
    s=change(s,"cat=h.flows","cat=h.flows;cat.review[0]='买家评价与质检'")
    s=s.replace("登录。上传 CSV 或 JSON 则仅做离线质检。","登录。输入 batch: 加 32 位评价批次号可离线回读。上传 CSV 或 JSON 则仅做离线质检。")
    s=change(s,"if(update)data.config=c;", """if(flow==='review'&&update&&c.file&&c.text.trim())throw Error('请选择链接采集或文件质检其中一种。')
    if(update)data.config=c;""")
    s=s.replace("function nodes(){return job?.nodes||cat[flow][1].map(name=>({name,status:'waiting',files:[]}))}", """function nodes(){
 const ns=job?.nodes||cat[flow][1].map(name=>({name,status:'waiting',files:[]}))
 if(flow==='review'&&job?.config?.text?.trim()&&!job.config.file)
  return ns.map((x,i)=>({...x,name:['核对 ASIN','采集与解码'][i]}))
 return ns
}""")
    s=s.replace("['Vibe Seller / 行级校验']","['买家媒体 / 行级校验']").replace("'Vibe Seller / 行级校验'","'买家媒体 / 行级校验'")
    s=s.replace("['核对 ASIN','采集与解码'][i]", "['校验来源','采集或回读'][i]")
    html=html.replace('Amazon 美国站及美客多墨西哥、巴西站 ·','美客多墨西哥与巴西 ·').replace('Amazon 读取商品页顶部买家评价和买家媒体。','<a href="http://127.0.0.1:15693/#review">Amazon 美国站请点击这里，使用流序采集</a>。').replace('粘贴商品详情链接，Amazon 请先在 Ego Lite 登录','在此粘贴美客多商品链接')
    node=f.with_name('nodes.py')
    n=change(node.read_text('utf8'),"def tools(i):\n    import biz5", """def tools(i):
    if cfg['flow']=='review' and not cfg.get('file'):
        from buyer_node import collect
        if collect(globals(),i):return
    import biz5""")
    if not all(t in s for t in ("输入 batch:","校验来源","买家评价与质检","Amazon 评价与实拍")):
        raise ValueError("流序界面有变动，请复核")
    return {f:s.encode(),panel:html.encode(),node:n.encode(),f.with_name("buyer_node.py"):(HERE/"node.py").read_bytes()}

def skills():
    edits={}
    guide=SKILLS/"local-workflow-optimizer/references/live-cases.md"
    text=change(guide.read_text("utf8"),"仅限已验证的美客多墨西哥和巴西公开页。",
                "支持 Amazon 美国站和美客多墨西哥、巴西站。Amazon 使用 Ego Lite 已登录页面的顶部评价和买家轮播，详见 ../../video-commerce/references/FLOW.md。")
    edits[guide]=text.encode()
    for skill,phrase in [
        ("local-workflow-optimizer","支持 Amazon 美国站买家正文、图片与完整视频批采。"),
        ("video-commerce","支持 Amazon US 商品评价、买家图及视频采集。"),
        ("video-benchmark-kit","支持按 Amazon 买家评价 ID 查找图和视频。")
    ]:
        path=SKILLS/skill/"SKILL.md"
        text=path.read_text("utf8")
        desc=install.TRIGGERS[skill]
        text=change(text,desc,desc+phrase)
        edits[path]=text.encode()
    return edits


def plan():
    edits=runtime()|documents()|skills()
    for name,sub in [('flow.py','scripts'),('FLOW.md','references')]:
        edits[SKILLS/'video-commerce'/sub/name]=(HERE.parent/name).read_bytes()
    return edits


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    edits=plan()
    if args.apply:
        print(install.apply(edits))
    else:
        print([str(p) for p,data in edits.items() if install.current(p)!=data])
