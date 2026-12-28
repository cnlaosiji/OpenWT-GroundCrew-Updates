"""Trusted local pairing tool. Run with the target's embedded Python and -B.
The ZIPs are data only. This tool only accepts one locally pinned release and build.
"""
import argparse, hashlib, io, json, os, re, stat, sys, tempfile, uuid, zipfile
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from layout import (ADAPTER, BUILD, COMP, CONFIG, GAME, GUI, HELP, HERE, MOD, OWNER,
                    PATHS, PKG, REG, STOCK, VERSION, composer, encoded, helper, need, sha)

PIN=json.loads((HERE/'pins.json').read_bytes())
STORE='work/groundcrew-wop.fc'
RECEIPT=STORE+'/installed.json'
LOCK='work/release-263.lock'
LIVE=PATHS+(RECEIPT,)
BLOCKERS=['work/update-txn','work/mod-runtime/pending-change','work/mod-mount-live',
          'work/offline263-active.request','work/standalone-patch-txn',
          '.wop-launcher/standalone/pending.json','work/decals-1.8.lock']
def check_path(p):
    for part in reversed([p,*p.parents]):
        if os.path.lexists(part):
            s=part.lstat()
            need(not (getattr(s,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT)
                 and not part.is_symlink(),'拒绝重解析路径 '+str(part))
            if part!=p:need(part.is_dir(),'路径不是目录 '+str(part))
    return p
def read(p,limit=16<<20):
    check_path(p)
    if not p.exists():return None
    need(p.is_file() and p.stat().st_size<=limit,'不是受支持的普通文件 '+str(p))
    return p.read_bytes()
def digest(b):return sha(b) if b is not None else None
def hashes(contents):return {name:digest(b) for name,b in contents.items()}
def atomic(p,b):
    check_path(p)
    if b is None:
        p.unlink(missing_ok=True)
        return
    p.parent.mkdir(parents=True,exist_ok=True)
    check_path(p)
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as fh:
        tmp=Path(fh.name)
        try:
            fh.write(b);fh.flush();os.fsync(fh.fileno())
        except BaseException:
            fh.close();tmp.unlink(missing_ok=True);raise
    try:os.replace(tmp,p)
    finally:tmp.unlink(missing_ok=True)
def local_files(root):return {n:read(root/n) for n in LIVE}
def idle(root):
    for n in BLOCKERS:need(not os.path.lexists(root/n),'仍有会话或未结束的事务 '+n)
    need(not os.path.lexists(root/'Mod/wop.fc'),'同名目录冲突')
def same_root(recorded,root):
    return isinstance(recorded,str) and Path(recorded).is_absolute() and Path(recorded)==root

def host(root):
    need(Path(sys.executable).resolve()==root/'runtime/python/python.exe' and sys.flags.dont_write_bytecode,
         '请使用目标目录 runtime/python/python.exe -B -X utf8')
    need(os.name=='nt','此安装器适用于 Windows')
    check_path(root)
    idle(root)
    for manifest in ('manifests/client.json','manifests/published.json'):
        meta=json.loads(read(root/manifest))
        need(meta.get('buildId')==BUILD,'目标构建不匹配 '+manifest)
        if manifest.startswith('manifests/client'):
            need(meta.get('openwtVersion')=='1.0.2' and meta.get('clientBuild')=='2.63.0.32','客户端版本不匹配')
    for name,d in PIN['stock'].items():
        p=check_path(root/name)
        with p.open('rb') as f:need(hashlib.file_digest(f,'sha256').hexdigest()==d,'上游文件变化 '+name)
    need(PIN['version']==VERSION and PIN['buildId']==BUILD,'工具版本不匹配')
    for n in ('Mod','work','work/mod-runtime'):check_path(root/n)
def package(folder):
    expected=dict(schema=1,id=OWNER,version=VERSION,buildId=BUILD,mod=MOD,adapter=ADAPTER)
    try:
        data=json.loads(read(folder/'artifacts.json',4096))
    except (ValueError,TypeError) as exc:
        raise PairError('package_invalid','配套索引缺失或无效。') from exc
    need(data==expected and type(data['schema']) is int,'索引输入不匹配')
    blobs={name:read(folder/name,1<<20) for name in [MOD,ADAPTER]}
    need(hashes(blobs)==PIN['artifacts'],'包缺失、被修改或不是受信配对')
    def members(name,allowed):
        with zipfile.ZipFile(io.BytesIO(blobs[name])) as z:
            need(sorted(z.namelist())==sorted(allowed) and all(i.file_size<1<<20 for i in z.infolist()),'包结构异常')
            return {k:z.read(k) for k in allowed}
    mod=members(MOD,['mod.json','scripts/policy_common.das'])
    m=json.loads(mod['mod.json'])
    need(m['id']==OWNER and m['apiVersion']==2 and m['version']==VERSION and m['dependencies']==[],'原生声明不匹配')
    files=members(ADAPTER,['adapter.json','session-patches.json'])
    meta=json.loads(files['adapter.json'])
    data=json.loads(files['session-patches.json'])
    need(meta['id']==OWNER and meta['version']==data['version']==VERSION and meta['buildId']==BUILD
         and meta['modSha256']==sha(blobs[MOD]) and meta['payloadSha256']==sha(files['session-patches.json'])
         and meta['upstreamComposer']==STOCK and meta['composerSha256']==PIN['composer']
         and meta['policySha256']==data['policy']['sha256']==sha(mod['scripts/policy_common.das']),'适配信息不匹配')
    code=helper(data)
    need(sha(code)==meta['helperSha256']==PIN['helper'],'桥接模板不匹配')
    return blobs[MOD],code,data,mod['scripts/policy_common.das']
def replay(root,data,code,policy):
    # Both patches must succeed in memory before any new files are installed.
    import wtvromfs as vr
    ns={}
    need(sha(code)==PIN['helper'],'未核验的适配代码')
    exec(compile(code,HELP,'exec'),ns)
    key=data['policy']['path']
    doc={'loaded':[OWNER],'report':[dict(id=OWNER,version=VERSION)],'ecsScripts':{key:dict(owner=OWNER)}}
    for group,name in [('game',GAME),('gui',GUI)]:
        a=vr.load_archive(root/name)
        need(not vr.checksum_problems(a),'归档完整性异常 '+name)
        wanted={s.encode() for s in data[group]}
        table={e.name:a.inner_bytes[e.offset:e.offset+e.size] for e in a.inner.entries if e.name in wanted}
        if group=='game':
            need(key.encode() not in {e.name for e in a.inner.entries},'策略目标已存在')
            table[key.encode()]=policy
        ns['apply_pair'](table,doc,group)
        need(all(sha(table[k.encode()])==v['after'] for k,v in data[group].items()),'合成校验失败')
def classify(d):
    sig=tuple(d[n] for n in (COMP,HELP,PKG))
    legacy=PIN['legacy']
    if sig==(STOCK,None,None):return 'clean'
    if sig==(STOCK,None,PIN['artifacts'][MOD]):return 'native-only'
    if sig==(legacy['composer'],legacy['helper'],legacy['package']):return 'upgrade-1.3.0'
    if sig==(PIN['composer'],PIN['helper'],PIN['artifacts'][MOD]):return 'paired'
    raise ValueError('未知合成器、适配器、模组版本或不完整组合，保留现有文件')
def stock_composer(body,kind):
    if kind=='clean' or kind=='native-only':return body
    tag=('integrate' if kind=='upgrade-1.3.0' else 'apply_pair')
    lines=body.splitlines(keepends=True)
    for i in reversed(range(len(lines))):
        if lines[i].strip().startswith(('from core.wop_firecontrol import '+tag).encode()):
            del lines[i-1:i+2]
    raw=b''.join(lines)
    need(sha(raw)==STOCK and composer(raw,kind=='upgrade-1.3.0')==body,'无法还原受信上游')
    return raw
def active(doc):return OWNER in doc.get('loaded',[])

def conflicts(mgr,doc,rows):
    blocked=mgr.mc.blocked(doc.get('conflicts',[]))
    invalid=[str(r.get('id') or r.get('name') or '?') for r in rows if r.get('error') and not r.get('missing')]
    return blocked,invalid

def verify_preview(mgr,doc,rows):
    blocked,invalid=conflicts(mgr,doc,rows)
    if blocked or invalid:
        raise PairError('conflict','未解决的资源冲突或无效包：'+str(blocked or ', '.join(invalid))[:300])

def check_current(root,mgr,before):
    doc,rows,_=mgr.preview(root)
    verify_preview(mgr,doc,rows)
    if not before[REG] or doc!=json.loads(before[REG]):
        raise PairError('registry_pending','原生清单与注册表不同，需先在原生管理器同步。')
    return doc

def plan(root,folder):
    import mod_manager as mgr
    before=local_files(root)
    kind=classify(hashes(before))
    pkg,code,data,policy=package(folder)
    raw=stock_composer(before[COMP],kind)
    replay(root,data,code,policy)
    cfg=mgr.loader.config(root)
    enabled=cfg['enabled'].get(OWNER,True)
    if kind=='paired':
        need(before[RECEIPT] is not None,'配套回执缺失')
        load_install(root,before)
        doc=check_current(root,mgr,before)
        need(active(doc)==enabled,'注册表与模组开关不一致')
        return before,before,kind,enabled
    need(before[RECEIPT] is None,'已有安装记录，需先检查上次安装')
    src=mgr.sources_for(root)
    action='install' if not before[PKG] else 'update'
    if kind!='native-only':
        check=mgr.manage(root,action,str(folder/MOD))
        need(check['ok'] and not check.get('waiting') and not check.get('removed'),check.get('error') or '存在冲突或暂停的模组')
    # Keep user switches. The official API normally enables packages on update.
    cfg['enabled'][OWNER]=enabled
    current,_,_=mgr.preview(root,sources=src)
    src[MOD]=folder/MOD
    doc,rows,_=mgr.preview(root,sources=src,settings=cfg)
    owners=[r for r in rows if r.get('id')==OWNER]
    need(len(owners)==1 and not owners[0].get('error') and owners[0].get('version')==VERSION,'模组重复或无效')
    need(active(doc)==enabled and set(doc['loaded'])-{OWNER}==set(current['loaded'])-{OWNER},'启用状态或其他模组将受影响')
    verify_preview(mgr,doc,rows)
    need(read(folder/MOD)==pkg,'预览期间模组发生变化')
    updated=dict(before)
    updated.update({COMP:composer(raw),HELP:code,PKG:pkg,CONFIG:encoded(cfg),REG:encoded(doc)})
    need(sha(updated[COMP])==PIN['composer'],'合成器结果不匹配')
    return before,updated,kind,enabled


def tid_dir(root,tid):
    need(isinstance(tid,str) and re.fullmatch('[0-9a-f]{32}',tid),'事务 ID 无效')
    return check_path(root/STORE/tid)
def backup(root,before,tid):
    store=tid_dir(root,tid)
    store.mkdir(parents=True)
    for i,n in enumerate(LIVE):
        if before[n] is not None:atomic(store/str(i),before[n])
    need(load_backup(root,tid,hashes(before))==before,'备份回读失败')
def load_backup(root,tid,expected):
    store=tid_dir(root,tid)
    saved={n:read(store/str(i)) for i,n in enumerate(LIVE)}
    need(hashes(saved)==expected,'备份损坏')
    classify(expected)
    return saved
def load_install(root,before):
    need(before[RECEIPT] is not None and classify(hashes(before))=='paired','缺少配套安装记录')
    record=json.loads(before[RECEIPT])
    need(record.get('buildId')==BUILD and record.get('version')==VERSION and same_root(record.get('root'),root),'安装记录不匹配')
    actual=hashes(before)
    actual.pop(RECEIPT)
    if record['installed']!=actual:
        # Allow a normal enable/disable of this mod alone. Recompute both states
        # via the pinned native loader, never disregard an unrelated edit.
        import mod_manager as mgr
        cfg=mgr.loader.config(root)
        now,_,_=mgr.preview(root,settings=cfg)
        need(encoded(cfg)==before[CONFIG] and encoded(now)==before[REG],'安装后配置或注册表有额外改动')
        cfg['enabled'][OWNER]=not cfg['enabled'][OWNER]
        orig,_,_=mgr.preview(root,settings=cfg)
        restored={**actual,CONFIG:sha(encoded(cfg)),REG:sha(encoded(orig))}
        need(record['installed']==restored,'安装后其他模组或设置有变化，请先恢复原组合')
    saved=load_backup(root,record['id'],record['before'])
    need(classify(record['before']) in ('clean','native-only','upgrade-1.3.0') and saved[RECEIPT] is None,'非法初始状态')
    return saved
def release(root,marker):
    path=root/LOCK
    need(read(path)==marker,'锁已变化，保留现场')
    path.unlink()
def recover(root):
    idle(root)
    marker=read(root/LOCK,8192)
    if marker is None:return 'nothing-to-recover'
    rec=json.loads(marker)
    need(rec.get('owner')=='groundcrew/wop.fc' and same_root(rec.get('root'),root)
         and rec.get('build')==BUILD and rec.get('version')==VERSION
         and rec.get('operation') in ('install','rollback'),'非本工具的更新锁')
    folder=tid_dir(root,rec['id'])
    need(read(folder/'intent.json')==marker,'恢复记录不匹配')
    old=load_backup(root,rec['id'],rec['before'])
    need(set(rec['after'])==set(LIVE),'无效事务文件')
    classify(rec['after'])
    now=local_files(root)
    for n in LIVE:
        need(digest(now[n]) in (rec['before'][n],rec['after'][n]),'事务中检测到第三方更改 '+n)
    for n in reversed(LIVE):
        if now[n]!=old[n]:
            need(read(root/n)==now[n],'恢复期间文件变化 '+n)
            atomic(root/n,old[n])
    need(local_files(root)==old,'恢复校验失败')
    release(root,marker)
    return 'restored-before-'+rec['operation']
def transaction(root,op,before,after,fault=None):
    # Hard-link a complete, flushed marker without overwriting a live upstream lock.
    # The same marker blocks OpenWT launch and native mod actions after a power loss.
    idle(root)
    tid=uuid.uuid4().hex
    folder=tid_dir(root,tid)
    if op=='install':
        record=dict(id=tid,version=VERSION,buildId=BUILD,root=str(root),before=hashes(before),
                    installed=hashes({n:after[n] for n in PATHS}))
        after[RECEIPT]=encoded(record)
    backup(root,before,tid)
    marker=encoded(dict(owner='groundcrew/wop.fc',root=str(root),build=BUILD,version=VERSION,id=tid,
                        operation=op,before=hashes(before),after=hashes(after)))
    atomic(folder/'intent.json',marker)
    need(local_files(root)==before,'备份时文件变化')
    idle(root)
    os.link(folder/'intent.json',root/LOCK)
    try:
        idle(root)
        need(local_files(root)==before,'上锁后文件变化')
        for n in LIVE:
            if after[n]==before[n]:continue
            need(read(root/n)==before[n],'写入时文件变化 '+n)
            atomic(root/n,after[n])
            if fault:fault(n)
        need(local_files(root)==after,'提交校验失败')
        if op=='install':
            # Regenerate the native registry from the on-disk package, not the download path.
            import mod_manager as mgr
            observed,_,_=mgr.preview(root)
            need(observed==json.loads(after[REG]),'原生注册表回读失败')
            load_install(root,after)
        release(root,marker)
    except BaseException:
        recover(root)
        raise
    return tid
def action(root,folder,op,token=None,fault=None):
    root=check_path(Path(root).absolute())
    folder=check_path(Path(folder).absolute())
    need(root==root.resolve(),'请使用真实路径')
    sys.path.insert(0,str(root/'tools'))
    host(root)
    import mod_transaction
    with mod_transaction.locked(root):
        idle(root)
        if op=='recover':
            return dict(result=recover(root))
        need(not os.path.lexists(root/LOCK),'更新进行中或配套事务待恢复')
        if op in ('preview-rollback','rollback'):
            before=local_files(root)
            after=load_install(root,before)
            import mod_manager as mgr
            check_current(root,mgr,before)
            kind=classify(hashes(after))
            opName='rollback'
            enabled=None if not after[PKG] else (OWNER in json.loads(after[REG] or b'{}').get('loaded',[]))
        else:
            need(op in ('preflight','install'),'无效操作')
            before,after,kind,enabled=plan(root,folder)
            opName='install'
        plan_id=sha(encoded([opName,str(root),PIN,hashes(before),hashes(after)]))
        report=dict(operation=opName,buildId=BUILD,version=VERSION,baseline=kind,
                    installed=bool(after[PKG]),paired=opName=='install',canRollback=opName=='install',
                    enabled=enabled,changed=[n for n in PATHS if before[n]!=after[n]],token=plan_id)
        if op.startswith('pre'):return report
        need(token==plan_id,'预检过期，请重新预检')
        if before==after:return dict(report,result='unchanged')
        host(root)
        report['backup']=STORE+'/'+transaction(root,opName,before,after,fault)
        report['result']='applied'
        return report
class PairError(ValueError):
    def __init__(self,code,message):
        self.code=code
        super().__init__(message)

def fields():
    return dict(ok=True,id=OWNER,version='',enabled=False,active=None,paired=False,
                canRollback=False,message='',installed=False,nativeActive=None,
                registered=None,composition='unknown',mounted=None,networkUsed=False,
                targetVersion=VERSION,buildId='',state='unknown',code='ok')

def finish(out,state,message,*,error=False,**extra):
    out.update(extra)
    out.update(ok=not error,state=state,code=state,message=message)
    if error:out.update(error=message,errorCode=state)
    return out

def load_local(root,out):
    raw=local_files(root)
    sig=hashes(raw)
    out['installed']=raw[PKG] is not None
    if out['installed']:
        try:
            with zipfile.ZipFile(io.BytesIO(raw[PKG])) as z:
                info=z.getinfo('mod.json')
                need(info.file_size<=1048576,'模组元数据超限')
                meta=json.loads(z.read(info))
                if meta.get('id')==OWNER and isinstance(meta.get('version'),str):
                    out['version']=meta['version'][:64]
        except (ValueError,TypeError,AttributeError,KeyError,OSError,RuntimeError,zipfile.BadZipFile):
            pass
    out['paired']=((sig[COMP],sig[HELP],sig[PKG])==(PIN['composer'],PIN['helper'],PIN['artifacts'][MOD]))
    cfg=json.loads(raw[CONFIG] or b'{}')
    switches=cfg.get('enabled',{}) if isinstance(cfg,dict) else cfg
    if out['installed']:
        out['enabled']=(OWNER in switches if isinstance(switches,list) else switches.get(OWNER,True) is True)
    if raw[REG] is not None:
        reg=json.loads(raw[REG])
        if isinstance(reg,dict) and isinstance(reg.get('loaded'),list):
            out['registered']=active(reg)
    return raw,sig

def mount_status(root,out,raw):
    # The host swaps archives during a session. Never treat them as stock, call
    # recover(), or claim a running game on the evidence of a directory alone.
    d=check_path(root/'work/mod-mount-live')
    if not d.is_dir() or not (root/'work/offline263-active.request').is_file():
        return finish(out,'session_busy','会话正在切换或挂载记录待恢复，未检查实时加载。')
    expected={}
    for name,prefix in [(GAME,'game-'),(GUI,'gui-')]:
        ref=read(d/(prefix+'expected.txt'),128)
        if not ref:return finish(out,'session_busy','会话记录不完整，未核实火控挂载。')
        digest0=read(d/(prefix+'baseline.sha256'),128)
        if digest0!=PIN['stock'][name].encode() or not re.fullmatch(b'[0-9a-f]{64}',ref):
            return finish(out,'mount_unknown','基线或挂载标记不匹配。')
        with check_path(root/name).open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=ref.decode():
                return finish(out,'mount_unknown','挂载尚未完成或资源已变化。')
        expected[Path(name).name]=ref.decode()
    # Require a matching native cache meta and registry for proof of active projection.
    cache=check_path(root/'work/mod-cache')
    if cache.is_dir() and out['paired'] and out['registered']:
        for p in cache.iterdir():
            if not re.fullmatch('[0-9a-f]{64}',p.name):continue
            try:meta=json.loads(read(p/'meta.json') or b'{}')
            except (ValueError,TypeError):continue
            if not isinstance(meta,dict):continue
            stamp=meta.pop('metaSHA256',None)
            canon=lambda o:json.dumps(o,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
            inputs=meta.get('inputs',{})
            if (isinstance(inputs,dict) and sha(canon(meta))==stamp and sha(canon(inputs))==p.name==meta.get('combo_sha256')
                and inputs.get('files',{}).get(CONFIG)==digest(raw[CONFIG])
                and inputs.get('registry')==digest(raw[REG]) and OWNER in meta.get('normalPackages',[])
                and all(meta.get('outputs',{}).get(n)==d for n,d in expected.items())
                and (root/'work/offline263-active.request').is_file() and local_files(root)==raw):
                return finish(out,'mounted','当前会话的火控挂载与注册表及缓存一致。',active=True,mounted=True,composition='ready')
    return finish(out,'mount_unknown','无法确定当前挂载属于哪套火控。')

def error_code(e):
    if isinstance(e,PairError):return e.code
    msg=str(e)
    for code,keys in [
        ('unsafe_path',('重解析','普通文件','真实路径','路径不是目录')),
        ('token_stale',('预检过期','预览已过期')),
        ('build_mismatch',('构建不匹配','客户端版本','工具版本')),
        ('busy',('会话','事务待恢复','更新进行中','更新锁','正在提交')),
        ('package_invalid',('两份','索引输入','包缺失','原生声明','适配信息','包结构','桥接模板','适配代码')),
        ('upstream_changed',('上游文件','归档完整性','受信上游','合成器结果')),
        ('unsupported_install',('未知合成器','同名目录','重复或无效')),
        ('rollback_blocked',('第三方更改','恢复期间','备份损坏','备份回读','改动','原组合','记录','回执','配套安装','初始状态')),
        ('conflict',('冲突','暂停','受影响','加载状态','停用其他包')),
        ('runtime_required',('目标目录 runtime','Windows'))]:
        if any(k in msg for k in keys):return code
    if isinstance(e,FileNotFoundError):return 'offline'
    if isinstance(e,(ValueError,TypeError,KeyError,zipfile.BadZipFile)):return 'invalid_data'
    return 'io_error' if isinstance(e,OSError) else 'internal_error'

def inspect_status(root):
    out=fields()
    try:
        root=check_path(Path(root).absolute())
        if not root.is_dir() or not (root/'manifests/client.json').is_file():
            return finish(out,'offline','本地 OpenWT 安装不可用，无法确认加载状态。',error=True,installed=None,enabled=None)
        need(root==root.resolve(),'请使用真实路径')
        out['buildId']=json.loads(read(root/'manifests/client.json')).get('buildId','')
        if out['buildId']!=BUILD:return finish(out,'build_mismatch','不支持此 OpenWT 构建。',error=True)
        if os.path.lexists(root/LOCK):
            try:
                marker=json.loads(read(root/LOCK,8192))
                owned=isinstance(marker,dict) and marker.get('owner')=='groundcrew/wop.fc' and same_root(marker.get('root'),root)
            except (ValueError,TypeError,OSError):owned=False
            return finish(out,'recovery_required' if owned else 'busy',
                          '火控事务进行中或待恢复，请确认操作结束后再恢复。' if owned else '更新锁存在，状态暂不可用。',installed=None,enabled=None)
        if any(os.path.lexists(root/k) for k in BLOCKERS if k not in ('work/mod-mount-live','work/offline263-active.request')):
            return finish(out,'busy','存在其他未完成事务，查询未执行恢复。',installed=None,enabled=None)
        if os.path.lexists(root/'Mod/wop.fc'):
            return finish(out,'unsupported_install','发现同名目录包，不能按受控 ZIP 核验。',error=True,installed=True,enabled=None)
        raw,sig=load_local(root,out)
        if any(os.path.lexists(root/n) for n in ('work/mod-mount-live','work/offline263-active.request')):
            return mount_status(root,out,raw)
        out['mounted']=False
        if out['installed'] and sig[PKG] not in (PIN['legacy']['package'],PIN['artifacts'][MOD]):
            return finish(out,'unknown_package','本地包与受信版本不符，已保留。',error=True)
        if sig[COMP] not in (STOCK,PIN['legacy']['composer'],PIN['composer']) or sig[HELP] not in (None,PIN['helper'],PIN['legacy']['helper']):
            return finish(out,'adapter_conflict','本地合成器或适配器有其他修改，未执行未知代码。',error=True)
        native_only=(sig[PKG]==PIN['artifacts'][MOD] and sig[HELP] is None and sig[COMP]==STOCK)
        if out['installed'] and not native_only and (sig[HELP] is None or sig[COMP]==STOCK):
            return finish(out,'missing_adapter','已安装普通包，缺少匹配的核心适配器，完整火控未生效。',active=False)
        if not out['installed'] and (sig[HELP] is not None or sig[COMP]!=STOCK or raw[RECEIPT] is not None):
            return finish(out,'missing_mod','适配器或安装记录仍在，缺少普通包。',active=False)
        kind=classify(sig)
        out['baseline']=kind
        host(root)
        sys.path.insert(0,str(root/'tools'))
        import mod_transaction
        with mod_transaction.locked(root):
            if local_files(root)!=raw or os.path.lexists(root/LOCK):
                return finish(out,'busy','核验期间文件发生变化，请刷新。')
            idle(root)
            import mod_manager as mgr
            # manage(status) automatically recovers pending writes; preview never does.
            doc,rows,_=mgr.preview(root)
            ours=[r for r in rows if r.get('id')==OWNER and not r.get('missing')]
            out['nativeActive']=active(doc)
            if len(ours)==1:out['enabled']=bool(ours[0].get('enabled',False))
            issue,invalid=conflicts(mgr,doc,rows)
            if issue or invalid:
                return finish(out,'conflict','模组组合存在冲突或无效包，需先在原生管理器处理。',conflict=str(issue)[:500],invalidMods=invalid[:20])
            synced=bool(raw[REG]) and json.loads(raw[REG])==doc
            if kind=='paired' and synced:
                try:
                    load_install(root,raw)
                    out['canRollback']=True
                except Exception as e:out['rollbackReason']=str(e)[:300]
            if kind=='clean':
                if ours:return finish(out,'unsupported_install','检测到其他路径的同名模组。',error=True,installed=True)
                return finish(out,'not_installed','未安装火控模组。',active=False)
            if len(ours)!=1 or ours[0].get('version')!=out['version']:
                return finish(out,'conflict','无法在原生清单中唯一识别当前包。')
            if kind=='native-only':
                return finish(out,'missing_adapter','普通包已安装，缺少匹配的核心适配器，完整火控未生效。',active=False)
            if kind=='paired' and not raw[RECEIPT]:
                return finish(out,'missing_receipt','配套文件完整但缺少安装回执，不能自动回退。')
            if not synced:
                return finish(out,'registry_pending','原生选择与注册表不一致，等待同步。')
            if not out['enabled'] and not out['nativeActive']:
                return finish(out,'disabled','已安装，当前停用。',active=False)
            if not out['nativeActive']:
                return finish(out,'inactive','已打开开关，原生管理器未加载该包。',active=False)
            from core.session_composer import SessionComposer
            status=SessionComposer(root).status(doc)
            state=status['state']
            out['composition']=state
            if state in ('invalid','blocked'):
                return finish(out,'cache_invalid' if state=='invalid' else 'conflict',status.get('error') or '缓存异常或合成被阻止。')
            if state not in ('ready','pending'):
                return finish(out,'unknown','原生合成状态无法确认。')
            # Native loaded membership and cache readiness are independent. Never infer a live mount here.
            out['active']=True
            if kind=='upgrade-1.3.0':
                return finish(out,'legacy','旧版 1.3.0 已加载，可预检升级。')
            if state=='pending':
                return finish(out,'pending','已加入原生加载清单，等待合成。')
            return finish(out,'ready','火控已加载，合成缓存就绪。')
    except Exception as e:
        return finish(out,error_code(e),str(e)[:500] or '状态查询失败',error=True,active=None,canRollback=False)

class Parser(argparse.ArgumentParser):
    def error(self,message):raise PairError('invalid_arguments',message)

def main():
    import contextlib
    try:
        cli=Parser(allow_abbrev=False)
        cli.add_argument('action',choices=['status','preflight','install','preview-rollback','rollback','recover'])
        cli.add_argument('--root',type=Path,required=True)
        cli.add_argument('--packages',type=Path,default=HERE.parent/'delivery')
        cli.add_argument('--token')
        args=cli.parse_args()
        with contextlib.redirect_stdout(sys.stderr):
            if args.action=='status':
                result=inspect_status(args.root)
            else:
                operation=action(args.root,args.packages,args.action,args.token)
                result=fields()
                result.update(version=VERSION,buildId=BUILD,state=args.action,enabled=None,
                              paired=None,installed=None,message={'preflight':'配套预检通过。','install':'配套安装完成。',
                              'preview-rollback':'回退预检通过。','rollback':'已回退到安装前状态。','recover':'恢复检查完成。'}[args.action])
                result.update(operation)
    except Exception as e:
        result=finish(fields(),error_code(e),str(e)[:500] or '操作失败',error=True,installed=None,enabled=None,paired=None)
    print(json.dumps(result,ensure_ascii=False))
    if not result['ok']:raise SystemExit(1)
if __name__=='__main__':main()


