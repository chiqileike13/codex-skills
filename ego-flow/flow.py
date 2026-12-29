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
    require(p["site_id"] in ("MLM","MLB") and item["site"] == p["site_id"]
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
                and src["group_id"] == card["group_id"] and uid not in group["cards"],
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


def draft(batch, rid):
    require(re.fullmatch(r"ego-[0-9a-f]{12,32}", batch), "请输入 retail.py 返回的批次号")
    folder = DATA/batch
    info = read(folder, "result.json")
    require(info["verified"] is True and info["run"] == batch, "非已验证商品批次")
    items = products(folder)
    require(len(items) + len(info["skipped"]) == info["total"], "未入库项数量不符")
    groups, failed = {}, 0
    if rid:
        require(re.fullmatch("[0-9a-f]{32}", rid), "评价批次号错误")
        groups, failed = reviews(DATA/"reviews"/rid, items)
    drafts = [draft_one(p, groups.get(p["permalink"])) for p in items]
    path = BENCH/"handoffs"/batch/(rid or "facts")/"drafts.json"
    changed = save(path, dict(mode="离线回读，非实时查询", products=batch, reviews=rid,
                              skipped=info["skipped"], failed_media=failed, drafts=drafts))
    return dict(path=str(path), changed=changed, skipped=len(info["skipped"]), failed_media=failed,
                items=[dict(id=d["product"]["id"], cards=d["analysis"]["cards"],
                            texts=d["analysis"]["count"], flagged=d["claims"]["flagged_reviews"],
                            languages=d["copy"]["languages"], shots=len(d["copy"]["shots"])) for d in drafts])

