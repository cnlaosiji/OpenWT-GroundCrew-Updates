"""Read-only check using trusted local copies. No package scripts are imported."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

tools = Path(sys.argv[1]).resolve()
output = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(tools))
import mod_graph
import pair

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

sample = output/'native'/'groundcrew.sample.zip'
with zipfile.ZipFile(sample) as z:
    assert z.namelist() == ['mod.json']
    manifest = json.loads(z.read('mod.json'))
    assert manifest['apiVersion'] == 2 and mod_graph.valid(manifest['id'])
    assert not manifest['defaultEnabled'] and not manifest['patches']
    assert mod_graph.declaration(manifest) == {}
mod, helper, data, policy = pair.package(output/'paired')
assert pair.sha(helper) == pair.PIN['helper']
assert pair.sha(policy) == data['policy']['sha256']
assert pair.sha(mod) == pair.PIN['artifacts'][pair.MOD]
print(json.dumps(dict(
    nativeId=manifest['id'], upstreamDeclaration={}, defaultEnabled=False,
    pairedId=pair.OWNER, version=pair.VERSION, buildId=pair.BUILD,
    pairPackage=True, policySha256=pair.sha(policy),
    trustedTools={name:digest(tools/name) for name in
                  ['mod_graph.py','pair.py','layout.py','pins.json','bridge.py']},
    installationAttempted=False
)))

