"""Single-link review intake for the existing Liuxu two-node review workflow."""
from pathlib import Path
import json
import os
import re
import shutil
import subprocess


def collect(ctx, i):
    out = ctx["out"]
    read, save, need, result = (ctx[k] for k in ("read","save","need","result"))
    state = read(out.parent/"state.json")
    cfg = state["config"]
    text = cfg.get("text","").strip()
    if not text or cfg.get("file"):
        return False
    need(state["flow"]=="review" and state["id"]==out.parent.name, "任务标识不一致")
    if not i:
        match = re.fullmatch(r"https://www\.amazon\.com/(?:[\w%+-]+/)?dp/([A-Za-z0-9]{10})/?(?:[?#][^\s]*)?",text)
        need(match, "请只填一条 https://www.amazon.com/dp/ 加十位 ASIN 的商品链接。文件质检请清空链接。")
        key = match[1].upper()
        save(out/"targets.json", ["https://www.amazon.com/dp/"+key])
        result("已确认 Amazon US · "+key+"。下一步仅采集买家评价。",["targets.json"])
        return True
    target = Path(ctx["prev"][0])/"targets.json"
    url, = read(target)
    need(re.fullmatch(r"https://www\.amazon\.com/dp/[A-Z0-9]{10}",url),"请重新校验 ASIN")
    runner = Path(__file__).resolve().parent.parent/"ego-reviews/job.py"
    env = os.environ.copy()
    env.pop("EGO_REVIEW_RESUME_SPACE",None)
    previous=state["nodes"][1].get("history",[])
    if previous and re.fullmatch(r"n2-\d+",previous[-1]["version"]):
        last=out.parent/previous[-1]["version"]/"result.json"
        if last.is_file():
            old=read(last)
            folder=Path(old["path"]).resolve()
            marker=folder/"check-tabs.txt"
            if (folder.parent==(ctx["H"]/"live-product-data/reviews").resolve()
                and old["items"][0]["source"]==url and not old["cards"]
                and old["items"][0]["status"] in ("验证或访问限制","请在 Ego Lite 登录 Amazon 后再采集")
                and marker.is_file()):
                env["EGO_REVIEW_RESUME_SPACE"]=marker.read_text().strip()
    proc = subprocess.run([ctx["LP"],"-B","-X","utf8",runner,target],
                          timeout=248,capture_output=True,env=env)
    need(proc.returncode in (0,2) and proc.stdout.strip(), "评价程序未完成，请检查登录和 Ego Lite 状态。")
    summary = json.loads(proc.stdout.decode("utf8").strip().splitlines()[-1])
    source = Path(summary["path"]).resolve()
    need(source.parent == (ctx["H"]/"live-product-data/reviews").resolve()
         and re.fullmatch("[a-f0-9]{32}",source.name), "批次目录不正确")
    record = read(source/"result.json")
    product, = record["items"]
    need(record["verified"] and product["source"] == url and product["site"]=="US", "评价或商品身份回读失败")
    files = ["reviews.csv","media_links.csv","membership.csv","products.csv","reviews.zip","result.json"]
    for name in files:
        shutil.copyfile(source/name,out/name)
        need(ctx["digest"](source/name)==ctx["digest"](out/name),"导出文件不一致")
    msg = ("Amazon · {cards} 张评价卡 · {texts} 条正文 · {photo} 张图 · "
           "{full} 个完整视频 · {failed} 个媒体失败").format(**record)
    if not record["cards"] or record["texts"]<record["cards"]:
        msg+=" · "+product["status"]
    if not record["cleanup"]:
        msg+=" · 请在 Ego Lite 交接页完成验证并返回原商品页，再仅重跑第 2 步"
    msg+=" · 评价批次 "+source.name
    result(msg,files,proc.returncode!=0 or not record["cleanup"] or record["texts"]<record["cards"])
    return True
