"""Verified Ego batches -> per-listing drafts. Liuxu sell runs -> checked shot lists."""
import argparse
import contextlib
import datetime as dt
import io
import json
import math
import os
from collections import defaultdict
from pathlib import Path
import re
import sys
import tempfile
import wave

HOME = Path.home()/".codex"
DATA = HOME/"live-product-data"
BENCH = HOME/"workflow-bench/flow-unified"
TOOLS = HOME/"skills/local-workflow-optimizer/scripts"
sys.path.extend([str(Path("D:/codex/git/build/flow-unified")), str(TOOLS)])
import chain
from chain import require, digest, read, analyze, script
import business
from precheck import child


def save(path, obj):
    data = json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2).encode()
    if path.is_file() and path.read_bytes() == data:
        return False
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    tmp = Path(f.name)
    try:
        require(json.loads(tmp.read_bytes()) == obj, "JSON 回读不符")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return True


def rows(db, query):
    result = db.execute(query)
    cols = [c[0] for c in result.description]
    return [dict(zip(cols, r)) for r in result.fetchall()]


def timestamp(s):
    t = dt.datetime.fromisoformat(s)
    require(t.tzinfo is not None, "采集时间缺少时区")
    return t.astimezone()


def products(folder):
    import duckdb
    items = read(folder, "products.json")
    require(items, "本批没有已验商品")
    with duckdb.connect(str(folder/"cases.duckdb"), read_only=True) as db:
        saved = rows(db, "select * replace (epoch_ms(observed) as observed) from products")
    index = {r["permalink"]: r for r in saved}
    require(len(saved) == len(items) == len(index), "商品数量不一致")
    seen = set()
    for p in items:
        site, key = p["site_id"], p["id"]
        currency = {"US":"USD", "MLM":"MXN", "MLB":"BRL"}.get(site)
        require(currency and currency == p["currency_id"] and math.isfinite(p["price"])
                and p["price"] > 0 and p["title"] and (site == "US" or p.get("variant")),
                "商品币种、价格、标题或规格缺失")
        r = index.get(p["permalink"])
        require(r and (site, key) not in seen and all(r.get(k) == v for k, v in p.items()
                if k != "observed") and round(timestamp(p["observed"]).timestamp()*1000) == r["observed"],
                "商品与 DuckDB 不一致或刊登重复")
        seen.add((site, key))
    return items


def validate_pair(p, item):
    require(p["site_id"] in ("US","MLM","MLB") and item["site"] == p["site_id"]
            and item["source"] == p["permalink"], "评价来源不匹配")
    expected = p.get("catalog_product_id") or p.get("user_product_id") or p["id"]
    require(expected == item["product"], "目录、用户商品或刊登号不匹配")
    start, end = timestamp(p["observed"]), timestamp(item["observed"])
    require(start <= end and start.date() == end.date(), "评价早于商品或跨采集日，请分开处理")


def reviews(folder, items):
    import duckdb
    info = read(folder, "result.json")
    require(info["verified"] is True, "评价批次未通过回读")
    with duckdb.connect(str(folder/"reviews.duckdb"), read_only=True) as db:
        sources, cards, membership, links = [rows(db, "select * from " + t) for t in
                                            ("products","reviews","membership","media_links")]
    idx = {c["review"]: c for c in cards}
    require(len(idx) == len(cards) == info["cards"] and
            sum(bool(c["body"].strip()) for c in cards) == info["texts"], "评价库数量不符")
    mapped = {}
    listings = {p["permalink"]: p for p in items}
    for src in sources:
        u = src["source"]
        require(u in listings and u not in mapped, "评价批次含未知或重复来源")
        validate_pair(listings[u], src)
        mapped[u] = dict(source=src, cards={})
    require(mapped and len(mapped) == len(info["items"]), "缺少评价来源")
    for rel in membership:
        group = mapped[rel["source"]]
        src, uid = group["source"], rel["review"]
        card = idx[uid]
        require(src["product"] == rel["product"] and src["site"] == card["site"]
                and (src["group_id"] == card["group_id"] or
                     (src["site"] == "US" and re.fullmatch(r"R[A-Z0-9]{8,22}", uid)))
                and uid not in group["cards"],
                "评价归属不一致")
        group["cards"][uid] = card
    require(set(idx) == {k for g in mapped.values() for k in g["cards"]}, "存在未关联的评价")
    media = defaultdict(list)
    checked = {}
    for link in links:
        uid = link["review"]
        require(uid in idx, "媒体没有对应评价")
        if link["status"] != "ok":
            continue
        name = link["path"]
        file = child(folder, name)
        require(file.is_relative_to((folder/"media").resolve()) and
                link["kind"] in {"full","photo","preview"}, "素材路径或类别错误")
        if file not in checked:
            checked[file] = digest(file)
        require(checked[file] == link["sha256"], "媒体回读失败")
        media[uid].append(dict(kind=link["kind"], file=name, sha256=checked[file],
                               seconds=float(link["seconds"]), usage="未确认，仅供内部选材"))
    for group in mapped.values():
        cs, src = group["cards"], group["source"]
        require(len(cs) == int(src["cards"]) and sum(bool(c["body"].strip()) for c in cs.values())
                == int(src["texts"]), "单商品评价数量不符")
        group["assets"] = {uid:media[uid] for uid in cs if media[uid]}
    return mapped, info["failed"]


def draft_one(p, group):
    cards = group["cards"] if group else {}
    src = group["source"] if group else {}
    refs = defaultdict(list)
    for uid, c in cards.items():
        if c["body"].strip():
            refs[chain.normalize(c["body"])].append(uid)
    a = analyze(dict(texts=[c["body"] for c in cards.values()], url=p["permalink"],
                     observed=src.get("observed"), reason=src.get("status") or "本批未采评价"))
    a.update(observed=src.get("observed"), group_id=src.get("group_id"),
             scope=src.get("scope"), cards=len(cards))
    for row in a["rows"]:
        row["review_ids"] = refs[chain.normalize(row["text"])]
        del row["text"]  # raw text remains in the private review database
    claims = chain.evaluate(p, a)
    # A shared review group does not prove the chosen variant has the same fit.
    safe = dict(claims, claims=[c for c in claims["claims"] if c["key"] != "fit"])
    copy = script(p, safe)
    ids = [k for k, c in cards.items() if c["stars"] in {"1", "2"}]
    return dict(product=p, analysis=a, claims=claims, copy=copy,
                check_low_stars=ids, candidate_media=group["assets"] if group else {},
                review="跨变体评价仅供人工核对。脚本为候选，未确认用图或发布授权。")


def product_batch(batch):
    if re.fullmatch("[0-9a-f]{24}", batch):
        run = BENCH/"runs"/batch
        state = read(run, "state.json")
        nodes = state["nodes"]
        require(state["flow"] == "product" and not state["busy"] and len(nodes) == 4,
                "请提供已完成的流序商品批次")
        folders = []
        for n in nodes:
            require(n["status"] in ("review", "done"), "商品批次含未完成节点")
            folder = child(run, n["version"])
            require(n["files"] and all(digest(child(folder, f["name"])) == f["sha"]
                                       for f in n["files"]), "商品节点文件已变化")
            folders.append(folder)
        items = products(folders[3])
        skipped = read(folders[2], "issues.json")
        require(len(items)+len(skipped) == len(read(folders[0], "links.json")), "商品数量不符")
        return items, skipped
    require(re.fullmatch(r"ego-[0-9a-f]{12,32}", batch), "请输入三站商品批次号")
    folder = DATA/batch
    info = read(folder, "result.json")
    require(info["verified"] is True and info["run"] == batch, "非已验证商品批次")
    items = products(folder)
    require(len(items) + len(info["skipped"]) == info["total"], "未入库项数量不符")
    return items, info["skipped"]


def draft(batch, rid):
    items, skipped = product_batch(batch)
    groups, failed = {}, 0
    if rid:
        require(re.fullmatch("[0-9a-f]{32}", rid), "评价批次号错误")
        groups, failed = reviews(DATA/"reviews"/rid, items)
    drafts = [draft_one(p, groups.get(p["permalink"])) for p in items]
    path = BENCH/"handoffs"/batch/(rid or "facts")/"drafts.json"
    changed = save(path, dict(mode="离线回读，非实时查询", products=batch, reviews=rid,
                              skipped=skipped, failed_media=failed, drafts=drafts))
    return dict(path=str(path), changed=changed, skipped=len(skipped), failed_media=failed,
                items=[dict(id=d["product"]["id"], cards=d["analysis"]["cards"],
                            texts=d["analysis"]["count"], flagged=d["claims"]["flagged_reviews"],
                            languages=d["copy"]["languages"], shots=len(d["copy"]["shots"])) for d in drafts])



def shot_list(p, claims, copy, board, version):
    lang = board["language"]
    require(lang in copy["languages"] and board["fps"] == 30 and
            len(board["shots"]) == len(copy["shots"]) > 0, "脚本和分镜数量或语种不符")
    pictures = dict(zip(p["images"], zip(p["image_urls"], p["image_sha256"])))
    evidence = {c["key"]: c for c in claims["claims"]}
    result = []
    cursor = 0
    for i, (x, line) in enumerate(zip(board["shots"], copy["shots"]), 1):
        require(cursor == x["frame"] < x["end"], "时间轴不连续")
        cursor = x["end"]
        require(x["claim"] == line["claim"] and x["voice"] == line[lang]["text"]
                and x["head"] == line[lang]["head"] and x["focus"] == line["focus"],
                "分镜与脚本不一致")
        url, sha = pictures[x["file"]]
        require(url == x["source"] and all(u in p["image_urls"] for u in x["other_photos"]),
                "画面与来源不符")
        result.append(dict(shot=i, sku=p["id"], variant=p.get("variant"), version=version,
                           start=x["frame"]/30, end=x["end"]/30, opening=x["frame"] < 90,
                           visual=x["file"], source=url, sha256=sha, other_photos=x["other_photos"],
                           voice=x["voice"], caption=x["caption"], evidence=evidence[x["claim"]],
                           usage="候选，待核实授权及实际使用"))
    require(cursor == board["frames"], "镜头与总帧数不一致")
    return result


def audit(jid):
    import audit_sell
    require(re.fullmatch("[0-9a-f]{24}", jid), "成片批次号错误")
    require(__debug__, "原验收器依赖断言，请关闭 Python -O")
    folder = BENCH/"runs"/jid
    state = read(folder, "state.json")
    nodes = state["nodes"]
    require(state["flow"] == "sell" and not state["busy"] and len(nodes) == 6 and
            all(n["status"] in {"done","review"} for n in nodes), "等待六步完成，先处理失败或待更新节点")
    with contextlib.redirect_stdout(io.StringIO()):
        audit_sell.audit(jid)
    images, comments, evidence, text, plan, out = [child(folder, n["version"]) for n in nodes]
    p, a = read(images, "product.json"), read(comments, "reviews.json")
    claims, copy = read(evidence, "claims.json"), read(text, "copy.json")
    refs = {x["ref"] for x in a["rows"]}
    require(len(refs) == a["count"] == claims["review_count"] and claims["url"] == p["permalink"]
            and set(claims["flagged_reviews"]) <= refs, "商品和评价证据不一致")
    for c in claims["claims"]:
        if isinstance(c["source"], list):
            require(c["source"] and set(c["source"]) <= refs, "卖点引用了未知评价")
    langs = read(plan, "voices.json")["ok"]
    require(langs and set(langs) <= {"zh","pt"}, "语种异常")
    target = BENCH/"handoffs"/jid/out.name
    outputs = {}
    for lang in langs:
        b = read(plan, f"board-{lang}.json")
        require(b["language"] == lang, "配音语种不符")
        shots = shot_list(p, claims, copy, b, text.name)
        with wave.open(str(plan/f"voice-{lang}.wav")) as w:
            require((w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()) ==
                    (48000, 1, 2, b["frames"]*1600), "配音与总帧数不一致")
        srt = (out/f"subtitles-{lang}.srt").read_text("utf-8").strip().split("\n\n")
        require(len(srt) == len(shots), "字幕条数错误")
        for i, x in enumerate(b["shots"]):
            timing = chain.smpte(x["frame"]) + " --> " + chain.smpte(x["end"]-1)
            require(srt[i].splitlines() == [str(i+1), timing, x["caption"]], "字幕时间或正文不符")
        media = business.check("media", out/f"case-{lang}.mp4")
        require(not media["issues"] and media["size"] == [1080,1920] and media["fps"] == "30/1"
                and abs(float(media["duration"])-b["frames"]/30) <= 1/30, "视频解码或格式异常")
        outputs[lang] = shots
    require(read(folder, "state.json")["revision"] == state["revision"], "验收期间任务已更新")
    for lang, shots in outputs.items():
        path = target/f"shots-{lang}.json"
        save(path, shots)
        require(not business.check("shots", path)["issues"], "原分镜校验未通过")
    return dict(path=str(target), source=str(out), languages={k:len(v) for k,v in outputs.items()},
                flagged=claims["flagged_reviews"], review=[i+1 for i,n in enumerate(nodes)
                if n["status"] == "review"], missing_languages=sorted(set(copy["languages"])-set(langs)),
                note="技术检查通过，仍需静音审首屏、核对商品与授权。未发布。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    d = modes.add_parser("draft", help="Read verified retail and optional review batches offline")
    d.add_argument("product_batch")
    d.add_argument("--reviews")
    modes.add_parser("audit", help="Check a completed sell run and export shots").add_argument("run")
    args = parser.parse_args()
    try:
        result = draft(args.product_batch, args.reviews) if args.mode == "draft" else audit(args.run)
    except Exception as e:
        print(json.dumps(dict(error=type(e).__name__, reason=str(e)[:180] or "原验收器检测到异常"),
                         ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 2 if any(result.get(k) for k in ("skipped","failed_media","missing_languages")) else 0


if __name__ == "__main__":
    sys.exit(main())
