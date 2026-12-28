"""GroundCrew wop.fc session bridge. The matching installer supplies DATA as a literal."""
from hashlib import sha256

DATA = None  # generated from pinned data, never import code from a ZIP

def apply_pair(table, doc, group):
    if "wop.fc" not in doc.get("loaded", []):
        return
    rows = [r for r in doc.get("report", []) if r.get("id")=="wop.fc"]
    key = DATA["policy"]["path"]
    owner = doc.get("ecsScripts", {}).get(key, {}).get("owner")
    if len(rows)!=1 or rows[0].get("version")!=DATA["version"] or owner!="wop.fc" or rows[0].get("error"):
        raise ValueError("地勤站火控与适配器不配套，请修复或停用 wop.fc")
    if group=="game" and sha256(table.get(key.encode(), b"")).hexdigest()!=DATA["policy"]["sha256"]:
        raise ValueError("火控策略指纹不匹配")
    changes={}
    for name, row in DATA[group].items():
        member=name.encode()
        raw=table.get(member)
        if (None if raw is None else sha256(raw).hexdigest())!=row["before"]:
            raise ValueError("原始脚本已变化或冲突 "+name)
        raw=raw or b""
        pieces=[]
        pos=0
        for start,end,repl in row["edits"]:
            if not pos<=start<=end<=len(raw):
                raise ValueError("适配位置无效")
            pieces.extend((raw[pos:start],repl.encode("utf8")))
            pos=end
        pieces.append(raw[pos:])
        new=b"".join(pieces)
        if sha256(new).hexdigest()!=row["after"]:
            raise ValueError("合成结果不匹配 "+name)
        changes[member]=new
    table.update(changes)

