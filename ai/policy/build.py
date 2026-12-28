"""Generate the portable session adapter. Pack mod/ separately with OpenWT 1.0.2 ModSDK."""
from pathlib import Path
from hashlib import sha256
import re
root=Path(__file__).resolve().parent
src=(root/'game.py').read_text(encoding='utf8')
digest=sha256((root.parent/'src/mod/scripts/policy_common.das').read_bytes()).hexdigest()
src,count=re.subn('POLICY_SHA = "[a-f0-9]+"','POLICY_SHA = "'+digest+'"',src)
assert count==1
for file,key in [('eyes_state','WATCH_STATE'),('stabilizer','STABILIZER'),('observe','OBSERVE'),('reports','CAP_HELPER')]:
    src+='\n'+key+'='+repr((root/(file+'.das')).read_text(encoding='utf8'))+'\n'
for file in ['integrate.py','gui.py']:
    src+='\n'+(root/file).read_text(encoding='utf8')
compile(src,'wop_firecontrol.py','exec')
(root/'dist/wop_firecontrol.py').write_text(src,encoding='utf8',newline='\n')
