# SPDX-License-Identifier: GPL-3.0-only
PIN={'id': 'groundcrew.fixes.v1_0_2', 'version': '0.1.1', 'category': '版本补丁', 'buildId': '2.63.0.32-9501ac2dfa2269b3', 'includes': ['GC102-001', 'GC102-002'], 'openwtVersion': '1.0.2', 'files': {'delta.json': 'be53aa6aa210845486e417c6b2976e8c2f797c271f9eb2b45fb01b1e5fbd6b0a', 'fixes.json': 'c60dce894e89d516378209301f81959d5d10e65e971163503b45add047652aa7', 'FIXES.md': '9fb9445728052de8cbfe10a08170fcabdbf8d373fa536654c083b7a5be0d3c6a'}, 'before': {'backend/maps.py': '1176253141628b7f21aa502a40cf68ddcb180cf152548827e67afb8a3444a113', 'client/gui.vromfs.bin': '166354f8b728f57276c1d8fcaff724dcdf20e7755144bf725b7a389525141522', 'data/mode-worlds/catalog.json': 'afecba3d35c4483a6a6803cf2ae4dd9d4aa973666b9e9821163036f473a07e31', 'core/reactive_gui.py': 'eba415286deee90f909e4fc78cc4e8d3082ba067edebc94e59aac47797bbaa0c', 'manifests/client.json': 'af80e61ede8e38ec7c0e6510ea54cec1ecef590b0fdc573133114ee448b6ce15', 'manifests/published.json': '8a17b83ca0632056455f4dabd1dc57e7891f9223256349ed8d7d6adf87d44041', 'backend/modifications.py': '7fbcf145a484b5d4533b0aa36bd077bdd6f84e9745044bc65f8c40fc6e74fc87', 'backend/service.py': 'f173895dafe1d520da4d8bea7b6a6717a8fbec97fe5034032baa63717ec5078a', 'data/modification-catalog.json': '3c3a4ca6924fc4190f8c9c2affe95e4ce76b9be9dfa3847c5de74adcba70a0b9', 'client/win64/aces.exe': 'b4513f5e0ccebe85b9c6cf61211f1f56edd79f99fe92eadc775a7a63a8c6b40a'}, 'after': {'core/reactive_gui.py': 'f68f4965d7efb117cd4fe1362b4aa86b1ea5c13a5d79c93170f873f88b328083', 'backend/maps.py': '6052f43eee3475d05d1b2927954f392cdfbc6b5804bfc49f21b3b5f9e1b2b39d'}}

import argparse, contextlib, ctypes as ct, hashlib, json, os, stat, sys, tempfile, zipfile
from pathlib import Path
from ctypes import wintypes as wt

ID=PIN['id']
LOCK='work/release-263.lock'
STORE='work/'+ID
RECEIPT=STORE+'/installed.json'
BLOCK=['work/'+n for n in ('update-txn','mod-runtime/pending-change','mod-mount-live','offline263-active.request','standalone-patch-txn','decals-1.8.lock')]+['.wop-launcher/standalone/pending.json']
TARGETS=tuple(PIN['after'])
sha=lambda b:hashlib.sha256(b).hexdigest()
def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':')).encode()
def need(ok,code):
    if not ok:raise ValueError(code)
def physical(p):
    for q in [*reversed(p.parents),p]:
        try:s=q.lstat()
        except FileNotFoundError:continue
        need(not s.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,'unsafe_path')
        if not stat.S_ISDIR(s.st_mode):
            need(q==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1,'unsafe_path')
    return p
def read(p,limit=2<<20):
    physical(p)
    try:
        with p.open('rb') as f:b=f.read(limit+1)
    except FileNotFoundError:return None
    need(len(b)<=limit,'oversize')
    return b
def digest(p):
    with physical(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def atomic(p,old,new):
    physical(p)
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
        tmp=Path(f.name)
        f.write(new)
        f.flush()
        os.fsync(f.fileno())
    try:
        need(read(p)==old,'changed')
        if old is None:os.rename(tmp,p) # Windows fails if destination appeared
        else:os.replace(tmp,p)
    finally:tmp.unlink(missing_ok=True)
def payload(path):
    import io
    raw=read(path,1<<20)
    need(raw,'missing_zip')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(sorted(z.namelist())==sorted(PIN['files']),'unexpected_entries')
        for e in z.infolist():
            need(e.orig_filename==e.filename and e.file_size<512*1024 and not e.flag_bits&1 and
                 e.compress_type in (0,8) and stat.S_IFMT(e.external_attr>>16) in (0,stat.S_IFREG),'unsafe_entry')
            b=z.read(e)
            need(sha(b)==PIN['files'][e.filename],'payload_hash')
            if e.filename=='delta.json':delta=json.loads(b)
    return delta,sha(raw)
def patch(old,n,d):
    row=d['changes'][n]
    need(sha(old)==PIN['before'][n]==row['before'],'bad_input')
    end=len(old)
    for a,b,s in reversed(row['edits']):
        need(0<=a<=b<=end,'range')
        old=old[:a]+s.encode()+old[b:]
        end=a
    need(sha(old)==PIN['after'][n]==row['after'],'bad_output')
    return old

K=ct.WinDLL('kernel32',use_last_error=True)
K.CreateMutexW.restype=K.CreateToolhelp32Snapshot.restype=wt.HANDLE
@contextlib.contextmanager
def mutex(root):
    name='Local\\OpenWT.mods.'+sha(str(root.resolve()).casefold().encode())
    h=wt.HANDLE(K.CreateMutexW(None,False,ct.c_wchar_p(name)))
    need(h.value,'mutex_failed')
    try:
        need(K.WaitForSingleObject(h,0) in (0,128),'busy')
        try:yield
        finally:K.ReleaseMutex(h)
    finally:K.CloseHandle(h)
def running():
    class Entry(ct.Structure):
        _fields_=[('size',wt.DWORD),('usage',wt.DWORD),('pid',wt.DWORD),('heap',ct.c_size_t),
                  ('module',wt.DWORD),('threads',wt.DWORD),('parent',wt.DWORD),('priority',wt.LONG),
                  ('flags',wt.DWORD),('exe',wt.WCHAR*260)]
    h=wt.HANDLE(K.CreateToolhelp32Snapshot(2,0))
    need(h.value not in (None,wt.HANDLE(-1).value),'process_probe')
    try:
        e=Entry()
        e.size=ct.sizeof(e)
        more=K.Process32FirstW(h,ct.byref(e))
        while more:
            if e.exe.casefold() in ('aces.exe','aces64.exe','openwt.exe'):return True
            more=K.Process32NextW(h,ct.byref(e))
        need(ct.get_last_error()==18,'process_probe')
        return False
    finally:K.CloseHandle(h)
def idle(r):
    need(not any(os.path.lexists(physical(r/n)) for n in BLOCK) and not running(),'busy')
def host(r):
    need(physical(r/'OpenWT.exe').is_file() and physical(r/'work').is_dir(),'wrong_root')
    for n,h in PIN['before'].items():
        if n not in TARGETS:need(digest(r/n)==h,'baseline:'+n)
    meta=json.loads(read(r/'manifests/client.json'))
    need(meta['buildId']==PIN['buildId'] and meta['openwtVersion']==PIN['openwtVersion'],'wrong_build')
def backup(r,n,h):
    return r/STORE/(PIN[h][n]+'.bak')
def saved(r,n,h):
    b=read(backup(r,n,h))
    need(b is not None and sha(b)==PIN[h][n],'backup_conflict')
    return b
def run(root,op,archive=None,token=None,fault=lambda _:None):
    r=physical(Path(root).absolute())
    need(r==r.resolve() and os.name=='nt','root')
    receipt=encode(dict(owner=ID,version=PIN['version'],root=sha(str(r).casefold().encode()),pins=sha(encode(PIN))))
    markers={k:encode(dict(owner=ID,action=k,receipt=sha(receipt))) for k in ('install','uninstall')}
    lock=r/LOCK
    rec=r/RECEIPT
    with mutex(r):
        idle(r)
        journal=read(lock)
        if journal is not None:
            need(journal in markers.values(),'foreign_lock')
            need(op=='recover','recovery_required')
        host(r)
        prior=read(rec)
        need(prior in (None,receipt),'receipt_conflict')
        current={n:read(r/n) for n in TARGETS}
        for n,b in current.items():
            need(b and sha(b) in (PIN['before'][n],PIN['after'][n]),'target_conflict:'+n)
        if journal is not None:
            # Roll back uncommitted or interrupted operations to their pre-action state.
            was=journal==markers['uninstall']
            dest={n:saved(r,n,'after' if was else 'before') for n in TARGETS}
            if was:
                for n in TARGETS:saved(r,n,'before')
            final=receipt if was else None
        else:
            was=prior is not None
            for n,b in current.items():
                need(sha(b)==PIN['after' if was else 'before'][n],'receipt_mismatch')
                if was:saved(r,n,'before')
            info=dict(id=ID,version=PIN['version'],installed=was,canRollback=was,launchAllowed=True)
            if op in ('status','prelaunch','recover'):return info
            action=op.removeprefix('preview-')
            need(action in markers,'action')
            install=action=='install'
            package=None
            if install:
                d,package=payload(Path(archive).absolute())
                dest={n:patch(saved(r,n,'before') if was else current[n],n,d) for n in TARGETS}
            else:dest={n:saved(r,n,'before') if was else current[n] for n in TARGETS}
            final=receipt if install else None
            plan=sha(encode([sha(receipt),action,was,package]))
            if op.startswith('preview-'):return dict(info,token=plan,changes=was!=install)
            need(token==plan,'stale_preview')
            if was==install:return dict(info,unchanged=True)
            physical(r/STORE).mkdir(exist_ok=True)
            for n in TARGETS:
                key='after' if was else 'before'
                p=backup(r,n,key)
                if read(p) is None:atomic(p,None,current[n])
                saved(r,n,key)
            idle(r)
            journal=markers[action]
            atomic(lock,None,journal)
            fault('lock')
        for n,b in dest.items():
            idle(r)
            need(read(lock)==journal,'lock_changed')
            if current[n]!=b:atomic(r/n,current[n],b)
            fault(n)
        need(all(read(r/n)==b for n,b in dest.items()),'write_failed')
        need(read(rec)==prior and read(lock)==journal,'changed')
        if prior!=final:
            if final is None:rec.unlink()
            else:atomic(rec,prior,final)
        fault('receipt')
        need(read(rec)==final and read(lock)==journal,'changed')
        lock.unlink()
        return dict(id=ID,version=PIN['version'],installed=bool(final),canRollback=bool(final),launchAllowed=True)
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    cli.add_argument('op',choices=['status','prelaunch','recover','preview-install','install','preview-uninstall','uninstall'])
    cli.add_argument('--root',required=True)
    cli.add_argument('--zip')
    cli.add_argument('--token')
    args=cli.parse_args()
    try:
        result=run(args.root,args.op,args.zip,args.token)
        print(json.dumps(dict(ok=True,**result)))
    except Exception as e:
        print(json.dumps(dict(ok=False,launchAllowed=False,error=str(e) if type(e)==ValueError else type(e).__name__)))
        sys.exit(1)
