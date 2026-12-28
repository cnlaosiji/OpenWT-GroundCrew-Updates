"""Only two hard-coded hooks. No paths or installation commands come from a package."""
from hashlib import sha256
from pathlib import Path
import json

HERE=Path(__file__).resolve().parent
BUILD="2.63.0.32-9501ac2dfa2269b3"
VERSION="1.3.1"
OWNER="wop.fc"
MOD="wop.fc.zip"
ADAPTER="wop.fc.adapter.zip"
COMP="core/session_composer.py"
HELP="core/wop_firecontrol.py"
PKG="Mod/"+MOD
CONFIG="Mod/config.json"
REG="work/mod-runtime/registry.json"
PATHS=(PKG,CONFIG,REG,HELP,COMP)
STOCK="6e36c25755b55ef47067e15cefccd2f7d8ed079fc2fc89fc3bac972f577b5595"
GAME="client/game.vromfs.bin"
GUI="client/gui.vromfs.bin"
def sha(b):return sha256(b).hexdigest()
def need(cond,msg):
    if not cond:raise ValueError(msg)
def encoded(obj):return (json.dumps(obj,ensure_ascii=False,indent=2)+'\n').encode()
def composer(raw,legacy=False):
    need(sha(raw)==STOCK,"不支持的合成器")
    nl=b'\r\n' if b'\r\n' in raw else b'\n'
    for group,first,second in [('game',"if doc.get('hybridDrive'):","hybrid_drive.apply_game_table"),('gui','if sdk.needs_gui(doc):','sdk.apply_gui(table, doc)')]:
        anchor=b' '*12+first.encode()+nl+b' '*16+second.encode()
        need(raw.count(anchor)==1,"合成挂点变化")
        fn=("integrate_gui" if group=="gui" else "integrate") if legacy else "apply_pair"
        more="" if legacy else ", '"+group+"'"
        lines=["            if 'wop.fc' in doc.get('loaded', []):","                from core.wop_firecontrol import "+fn,"                "+fn+"(table, doc"+more+")"]
        raw=raw.replace(anchor,nl.join([s.encode() for s in lines]+[anchor]))
    compile(raw,COMP,'exec')
    return raw
def helper(data):
    source=(HERE/'bridge.py').read_bytes().replace(b'\r\n',b'\n')
    need(source.count(b'DATA = None')==1,'bridge template mismatch')
    body=source.replace(b'DATA = None',b'DATA = '+repr(data).encode())
    compile(body,HELP,'exec')
    return body

