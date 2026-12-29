"""Install only the managed sections and assets. Make a private rollback snapshot."""
import argparse
import datetime as dt
import json
import os
import re
import tempfile
from hashlib import sha256
from pathlib import Path
from patch_chain import patched

HERE = Path(__file__).resolve().parent
SKILLS = Path.home() / ".codex/skills"
BENCH = Path.home() / ".codex/workflow-bench/flow-unified"
ENGINE = Path("D:/codex/git/build/flow-unified/chain.py")
BACKUPS = BENCH / "skill-backups"
START, END = "<!-- ego-flow:begin -->", "<!-- ego-flow:end -->"
TRIGGERS = {
    "video-commerce": "也用于将 Ego Lite 商品与评价批次转为卖点、口播或流序实图成片。",
    "video-local-production": "可验收流序商品配音试片、字幕和逐镜证据。",
    "video-benchmark-kit": "可从美客多评价库按评价 ID 取回候选媒体。",
    "mercado-libre": "支持 Ego Lite 墨巴采集和商品、评价、素材关联。",
    "local-workflow-optimizer": "支持流序商品批次验证与增量续跑。",
}


def integrate(original, section, trigger=""):
    text = original.decode("utf-8")
    if trigger and trigger not in text:
        text, count = re.subn(r"(?m)^(description: [^\r\n]+)", lambda m: m[1]+trigger, text, count=1)
        if not count:
            raise ValueError("缺少技能描述")
    if START in text or END in text:
        if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
            raise ValueError("请先核对技能文档的标记")
        head, tail = text.split(START)
        tail = tail.split(END)[1]
    else:
        # Keep existing links and other tools, including silent preview, intact.
        heading = "\n## "
        if heading not in text:
            raise ValueError("原技能缺少小节")
        head, tail = text.split(heading, 1)
        head, tail = head + "\n", "\n" + heading + tail
    marker = re.search(r"(?m)^<!-- [^\r\n]+ -->\r?\n\Z", head)
    if marker:
        head, tail = head[:marker.start()], "\n\n" + marker[0] + tail.lstrip("\r\n")
    return (head + START + "\n" + section.strip() + "\n" + END + tail).encode()


def plan(only_engine=False, skills=SKILLS, engine=ENGINE):
    edits = {engine: patched(engine.read_bytes())}
    if not only_engine:
        for name in ("flow.py", "FLOW.md"):
            folder = "scripts" if name.endswith(".py") else "references"
            edits[skills/"video-commerce"/folder/name] = (HERE/name).read_bytes()
        for skill, trigger in TRIGGERS.items():
            md = skills/skill/"SKILL.md"
            section = (HERE/"sections"/(skill+".md")).read_text("utf-8")
            edits[md] = integrate(md.read_bytes(), section, trigger)
    return edits


def put(path, data):
    if data is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    temp = Path(f.name)
    try:
        os.replace(temp, path)
        if path.read_bytes() != data:
            raise OSError("写后回读不符")
    finally:
        temp.unlink(missing_ok=True)


def current(p):
    return p.read_bytes() if p.exists() else None


def apply(edits, backups=BACKUPS):
    old = {p: current(p) for p in edits}
    changes = [p for p in edits if old[p] != edits[p]]
    if not changes:
        return {"changed": 0}
    folder = backups/dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    folder.mkdir(parents=True)
    manifest = []
    for i, p in enumerate(changes):
        if old[p] is not None:
            (folder/str(i)).write_bytes(old[p])
        manifest.append(dict(path=str(p), existed=old[p] is not None,
                             sha=sha256(edits[p]).hexdigest() if edits[p] is not None else None))
    (folder/"manifest.json").write_text(json.dumps(manifest, indent=2), "utf-8")
    written = []
    try:
        for p in changes:
            if current(p) != old[p]:
                raise ValueError("安装期间文件被修改，停止覆盖")
            written.append(p)
            put(p, edits[p])
    except BaseException:
        for p in reversed(written):
            put(p, old[p])
        raise
    return {"changed": len(changes), "backup": str(folder)}


def rollback(folder):
    if folder.resolve().parent != BACKUPS.resolve():
        raise ValueError("请提供安装时返回的备份目录")
    edits = {}
    for i, row in enumerate(json.loads((folder/"manifest.json").read_text("utf-8"))):
        p = Path(row["path"]).resolve()
        allowed = {ENGINE.resolve(), (BENCH/"photo-choices.json").resolve(), ENGINE.with_name("studio.js").resolve()}
        allowed.update(ENGINE.with_name(n).resolve() for n in ("nodes.py","buyer_node.py"))
        allowed.update((ENGINE.parent.parent/"ego-reviews"/name).resolve() for name in
                       ("reviews.mjs","job.py","assets.py","panel.html","capture.py"))
        if p not in allowed and not p.is_relative_to(SKILLS.resolve()):
            raise ValueError("备份路径异常")
        data = current(p)
        if (sha256(data).hexdigest() if data is not None else None) != row["sha"]:
            raise ValueError(f"{p.name} 已另行更新，不覆盖")
        edits[p] = (folder/str(i)).read_bytes() if row["existed"] else None
    return apply(edits)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--rollback", type=Path)
    options.add_argument("--engine-only", action="store_true")
    options.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.rollback:
        print(rollback(args.rollback))
    else:
        edits = plan(args.engine_only)
        if args.check:
            print([str(p) for p, data in edits.items() if current(p) != data])
        else:
            print(apply(edits))
