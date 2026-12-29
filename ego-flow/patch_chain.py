"""Apply only to the reviewed local Liuxu engine. No historical data or credentials."""
from hashlib import sha256

BASE = "14ce35ebfe4ce00a7ac06c9a4f737867969e682e16c5462ffd2027fda5da4fa2"
CHANGES = [
    ("stylus|pen|accessories", r"stylus|pen|correas?|alcas?|straps?|accessories"),
    ("soporte|plega", r"soporte|base giratoria|plega"),
    (r"falt\w*|defeito|danad\w*|roto",
     r"falt\w*|fataron|defeit\w*|defect\w*|amassad\w*|deform\w*|danad\w*|rot[oa]s?|no vienen las correas"),
    ("x=x.replace('sem defeitos','').replace('sem defeito','')",
     r"""x=re.sub(r'\b(?:sem defeitos?|mejor no pudo ser)\b','',x)"""),
    ("if good and not any(", "if case and good and not any("),
    ("if case and not claims:add('case'",
     "if case and not any(c['key'] in {'stand','clear','kit','blue','fold','a9'} for c in claims):add('case'"),
    ("if 'kit' in keys:\n        line('kit','贴膜和笔也有'",
     """if 'black' in keys and 'case' in keys:
        line('black','黑色款','这是黑色款，选购时核对颜色。',focus='detail')
    if 'tpu' in keys and 'case' in keys:
        line('tpu','TPU 材质','商品标注的材质是 T P U。',focus='detail')
    if 'kit' in keys:
        line('kit','贴膜和笔也有'"""),
    ("version='1.1',type=", "version='1.2',type="),
]


def patched(data):
    text = data.decode("utf-8")
    if all(text.count(after) == 1 for _, after in CHANGES):
        return data
    if sha256(data).hexdigest() != BASE:
        raise ValueError("chain.py 版本已变化，保留现有版本，先核对差异")
    for before, after in CHANGES:
        if text.count(before) != 1:
            raise ValueError("补丁位置不唯一")
        text = text.replace(before, after)
    compile(text, "chain.py", "exec")
    return text.encode("utf-8")
