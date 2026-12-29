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
    ("if case and ('funcao suporte' in desc or 'funcion de soporte' in desc or 'built-in stand' in desc):",
     r"""support=re.search(r'\b(funcao suporte|funcion de soporte|built-in stand|el soporte ajustable te permite colocar)\b',desc)
    excluded=re.search(r'\b(sem|sin|no|nao|without|not)\b[^.!?\n]{0,35}\b(stand|suporte|soporte)\b',desc)
    if case and support and not excluded:"""),
    ("def board(p,s,out,lang):",
     """def selected_photo(p,focus,choices):
    if focus not in choices:return None
    sha=choices[focus]
    require(sha in p['image_sha256'],'候选图不在本次商品图库，请重新核对选图。')
    return p['images'][p['image_sha256'].index(sha)]

def board(p,s,out,lang):"""),
    ("    parts=[x[lang]['text'] for x in s['shots']]",
     """    plan=Path.home()/'.codex/workflow-bench/flow-unified/photo-choices.json'
    choices=read(plan.parent,plan.name).get(p['id'],{}).get(p.get('variant',''),{}) if plan.is_file() else {}
    parts=[x[lang]['text'] for x in s['shots']]"""),
    ("        f,role=pick(p,x['focus'],idx,used)",
     """        chosen=selected_photo(p,x['focus'],choices)
        f,role=(chosen,'plain') if chosen else pick(p,x['focus'],idx,used)"""),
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
