"""Developer build from a *clean*, isolated 1.0.2 copy and a local known-good baseline."""
from pathlib import Path
import sys,json,hashlib,zipfile,difflib,subprocess,tempfile,os
base=Path(__file__).resolve().parents[1]
lab=Path(sys.argv[1]).resolve()
old=base/'policy'
target=base/'delivery'
sys.path[:0]=[str(base/'tools'),str(old/'dist'),str(lab/'tools')]
from layout import *
from layout import MOD,ADAPTER,OWNER,BUILD,VERSION,STOCK,COMP,HELP,GAME,GUI
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def raw_members(name,want):
    import wtvromfs
    a=wtvromfs.load_archive(lab/name)
    need(not wtvromfs.checksum_problems(a),name)
    return {e.name:a.inner_bytes[e.offset:e.offset+e.size] for e in a.inner.entries if e.name in want}
def zipped(out,entries):
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for name,data in sorted(entries.items()):
            i=zipfile.ZipInfo(name,(2026,1,1,0,0,0))
            i.create_system=3
            i.external_attr=0o100644<<16
            z.writestr(i,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
def edits(src,dst):
    # Only insert changed text. No game archives or copies of original files in the release.
    a=src.decode().splitlines(True)
    b=dst.decode().splitlines(True)
    offsets=[0]
    for s in a:offsets.append(offsets[-1]+len(s.encode()))
    moves=[]
    for tag,i,j,k,l in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
        if tag=='equal':continue
        before=''.join(a[i:j])
        after=''.join(b[k:l])
        head=os.path.commonprefix([before,after])
        before=before[len(head):];after=after[len(head):]
        tail=os.path.commonprefix([before[::-1],after[::-1]])[::-1]
        moves.append([offsets[i]+len(head.encode()),offsets[j]-len(tail.encode()),after[:len(after)-len(tail)]])
    return moves
def build():
    need(Path(sys.executable).resolve()==lab/'runtime/python/python.exe','use lab runtime')
    need(digest(lab/COMP)==STOCK,'restore lab stock first')
    import runpy
    (old/'dist').mkdir(exist_ok=True)
    for folder in (target,base/'build',base/'evidence'):folder.mkdir(exist_ok=True)
    runpy.run_path(str(old/'build.py'))
    pins_old=json.loads((base/'tools/pins.json').read_bytes())
    info={'files':{'wop_firecontrol.py':pins_old['legacy']['helper'],'WoP-FireControl-1.3.0.zip':pins_old['legacy']['package']}}
    import wop_firecontrol as f
    need(digest(old/'dist/wop_firecontrol.py')==info['files']['wop_firecontrol.py'],'wrong 130 helper')
    names=['mod.json','scripts/policy_common.das']
    entries={n:(base/'src/mod'/n).read_bytes() for n in names}
    man=json.loads(entries['mod.json'])
    need(man['id']==OWNER and man['version']==VERSION and man['dependencies']==[] and man['apiVersion']==2,'manifest')
    need(sha(entries[names[1]])==f.POLICY_SHA,'balance drift')
    out=base/'build/sdk.zip'
    with tempfile.TemporaryDirectory(dir=base/'build') as tmp:
        p=Path(tmp)/'checked.zip'
        r=subprocess.run([sys.executable,'-B','-X','utf8','ModSDK/openwt_mod_sdk.py','pack',base/'src/mod',p],cwd=lab,capture_output=True)
        (base/'evidence/sdk-pack.json').write_bytes(r.stdout)
        need(r.returncode==0 and json.loads(r.stdout)['ok'],(r.stdout+r.stderr)[-600:])
        out.write_bytes(p.read_bytes())
    with zipfile.ZipFile(out) as z:need(z.namelist()==names and all(z.read(n)==entries[n] for n in names),'SDK input changed; rerun --sdk')
    zipped(target/MOD,entries)
    policy=f.POLICY.decode()
    doc=dict(loaded=[OWNER],report=[man],ecsScripts={policy:dict(owner=OWNER)})
    data=dict(version=VERSION,policy=dict(path=policy,sha256=f.POLICY_SHA))
    expected={}
    for group,archive,stock,fn in [('game',GAME,f.STOCK,f.integrate),('gui',GUI,f.GUI_STOCK,f.integrate_gui)]:
        raw=raw_members(archive,stock)
        patched=raw.copy()
        if group=='game':patched[f.POLICY]=entries[names[1]]
        fn(patched,doc)
        data[group]={}
        for k,b in patched.items():
            if k==f.POLICY:continue
            n=k.decode()
            data[group][n]=dict(before=stock.get(k),after=sha(b),edits=edits(raw.get(k,b''),b))
        expected[group]=patched
    body=helper(data)
    ns={}
    exec(compile(body,HELP,'exec'),ns)
    for group,archive,stock in [('game',GAME,f.STOCK),('gui',GUI,f.GUI_STOCK)]:
        check=raw_members(archive,stock)
        if group=='game':check[f.POLICY]=entries[names[1]]
        ns['apply_pair'](check,doc,group)
        need(check==expected[group],'adapter drift')
    stock=(lab/COMP).read_bytes()
    payload=encoded(data)
    meta=dict(schema=1,kind='groundcrew.session-adapter',id=OWNER,version=VERSION,buildId=BUILD,modSha256=digest(target/MOD),policySha256=f.POLICY_SHA,
              payload='session-patches.json',payloadSha256=sha(payload),upstreamComposer=STOCK,composerSha256=sha(composer(stock)),helperSha256=sha(body))
    zipped(target/ADAPTER,{'adapter.json':encoded(meta),meta['payload']:payload})
    files=[GAME,GUI,'features/hangar/scripts/offline/aidirector.nut','core/ecs_scripts.py','core/mode_gui.py','core/sdk_extensions.py','backend/mod_manager.py','backend/mod_loader.py','backend/mod_transaction.py','tools/wtvromfs.py']
    pins=dict(buildId=BUILD,version=VERSION,stock={n:digest(lab/n) for n in files},artifacts={n:digest(target/n) for n in (MOD,ADAPTER)},helper=sha(body),composer=sha(composer(stock)),
              legacy=dict(composer=sha(composer(stock,True)),helper=info['files']['wop_firecontrol.py'],package=info['files']['WoP-FireControl-1.3.0.zip']))
    (target/'pins.json').write_bytes(encoded(pins))
    if pins!=pins_old:print('New fingerprints, do not install without review.')
    (base/'evidence/baseline-outputs.json').write_bytes(encoded({n.decode():sha(b) for table in expected.values() for n,b in table.items()}))
    (target/'artifacts.json').write_bytes(encoded(dict(schema=1,id=OWNER,version=VERSION,buildId=BUILD,mod=MOD,adapter=ADAPTER)))
    print(pins['artifacts'],pins['legacy'])
if __name__=='__main__':build()

