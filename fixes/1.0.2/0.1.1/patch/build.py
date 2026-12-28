# SPDX-License-Identifier: GPL-3.0-only
"""Build only from the pristine isolated fixture."""
import hashlib, json, math, pathlib
root=pathlib.Path(__file__).resolve().parent
lab=root/'lab'
sha=lambda x:hashlib.sha256(x).hexdigest()
maps='backend/maps.py'
gui='client/gui.vromfs.bin'
unit='scripts/offline/modifications.nut'
data='data/mode-worlds/catalog.json'
bridge='core/reactive_gui.py'
files=[maps,gui,data,bridge,'manifests/client.json','manifests/published.json',
       'backend/modifications.py','backend/service.py','data/modification-catalog.json']
before={n:sha((lab/n).read_bytes()) for n in files}
assert before[maps]=='1176253141628b7f21aa502a40cf68ddcb180cf152548827e67afb8a3444a113'
assert before[gui]=='166354f8b728f57276c1d8fcaff724dcdf20e7755144bf725b7a389525141522'
def gap(w):
 def center(side):
  pts=w[side+'SpawnPoints']
  return [sum(p['tm'][3][axis] for p in pts)/len(pts) for axis in (0,2)]
 return round(math.dist(center('blue'),center('red')))
dist={w['id']:gap(w) for w in json.loads((lab/data).read_bytes())['maps']
      if w['group']=='army' and w['difficulty']=='realistic'}
assert len(dist)==160
# Bind the local WOP mission gates to this exact OpenWT catalog at build time.
bands=json.loads((root/'ground-rules.json').read_bytes())
assert len(bands)==80
tasks={}
for w in json.loads((lab/data).read_bytes())['maps']:
 if w['group']!='army':continue
 key=pathlib.PurePosixPath(w['source']).stem
 diff=w['difficulty']
 assert diff in ('arcade','realistic') and key in bands
 assert w['id'] not in tasks
 tasks[w['id']]=bands[key][diff]
assert len(tasks)==320
rules="""
# GC102-002. Room BR gates for base Ground Arcade / Realistic missions only.
_GC_BANDS = %s

def _gc_random_ground(mode):
    return (mode.get('id') in ('offline_army_realistic','offline_army_arcade')
            and mode.get('group')=='army' and not mode.get('cooperative')
            and not mode.get('eventId') and 'customMode' not in mode
            and not mode.get('nightBattle'))

def _gc_allowed(world, mode, rating):
    if _gc_random_ground(mode) and world['id'] in _GC_BANDS:
        rating = mode.get('maxBattleRating', rating)
        band = _GC_BANDS[world['id']]
        if band is None or not band[0] <= rating <= band[1]:
            return False
    return _in_rating(world, rating)

""".replace('%s',repr(dict(sorted(tasks.items()))))
rules+="""
# GC102-002. Spawn-centroid distances in metres from this exact mission catalog.
_GC_DISTANCE = %s

def _gc_size_weight(world, br):
    gap = _GC_DISTANCE.get(world['id'])
    if gap is None:
        return 1.0
    if br < 4.3:
        return 0.1 if gap > 2500 else 0.4 if gap > 2000 else 1.0
    if br < 9.7:
        return 0.4 if gap > 2500 else 0.75 if gap > 2000 else 1.0
    return 0.4 if gap < 1100 else 0.75 if gap < 1400 else 1.0

""" % repr(dict(sorted(dist.items())))
level="""    tune_size = (_gc_random_ground(match) and match.get('id') == 'offline_army_realistic' and not selected_level
                 and fixed_level is None and not match.get('eventId') and 'customMode' not in match
                 and not layouts and all(m['id'] in _GC_DISTANCE for m in pool))
    if tune_size:
        size_rating = match.get('maxBattleRating', map_rating)
        by_level = {}
        for m in pool:
            by_level.setdefault(m['level'], []).append(m)
        factors = {}
        for key, variants in by_level.items():
            eligible = [m for m in variants if m['id'] not in queued_worlds] or variants
            factors[key] = sum(_gc_size_weight(m, size_rating) for m in eligible) / len(eligible)
        level = rng.choices(levels, weights=[factors[key] for key in levels], k=1)[0]
    else:
        level = rng.choice(levels)
"""
selected="""    if tune_size:
        selected = copy.deepcopy(rng.choices(candidates, weights=[
            _gc_size_weight(m, size_rating) for m in candidates], k=1)[0])
    else:
        selected = copy.deepcopy(rng.choice(candidates))
"""
helper="""
function gcModulesOnly(useGold, moduleCount, price, supplies, balance) {
  return !useGold && moduleCount > 0 && supplies > 0 && price <= balance && price + supplies > balance
}

"""
fallback="""  if (gcModulesOnly(useGold, quote.modules.len(), quote.silver, quote.supplySilver, profile.getProfile()?.silver ?? 0)) {
    quote.refillSupplies = false
    quote.supplies = {}
    quote.supplySilver = 0
  }
"""
def delta(path,edits):
 raw=path.read_bytes()
 out=raw
 result=[]
 for key,old,new in edits:
  assert raw.count(key.encode())==1,key
  start=raw.index(key.encode())
  assert raw[start:].startswith(old.encode())
  result.append([start,start+len(old.encode()),new])
 result.sort()
 for a,b,t in reversed(result):out=out[:a]+t.encode()+out[b:]
 return dict(before=sha(raw),after=sha(out),edits=result)
member=delta(lab/'gui'/unit,[('function bulkQuote(','',helper),('  quote.silver += quote.supplySilver','',fallback)])
modal='scripts/missions/mappreferencesmodal.nut'
old='minBR == maxBR ? minBR : $"{minBR} - {maxBR}"'
display=delta(lab/'gui'/modal,[(old,old,'row?.brRangeText ?? ('+old+')')])
hook="""
    # GC102-001. Operate on the session table only. Never touch stock archives.
    key = b'scripts/offline/modifications.nut'
    raw = table[key]
    if sha256(raw).hexdigest() != %r:
        raise ValueError('GC102-001: incompatible quote source')
    for a, b, text in reversed(%r):
        raw = raw[:a] + text.encode('utf8') + raw[b:]
    if sha256(raw).hexdigest() != %r:
        raise ValueError('GC102-001: quote delta failed')
    table[key] = raw
""" % (member['before'],member['edits'],member['after'])
hook+=hook.replace(unit,modal).replace(member['before'],display['before']).replace(member['after'],display['after']).replace(repr(member['edits']),repr(display['edits'])).replace('GC102-001','GC102-002').replace('quote','range')
changes={maps:delta(lab/maps,[
 ('def preferences(profile, mode_id','',rules),
 ('if not _in_rating(world, rating):','if not _in_rating(world, rating):','if not _gc_allowed(world, mode, rating):'),
 ('and _in_rating(m,map_rating)]','and _in_rating(m,map_rating)]','and _gc_allowed(m,match,map_rating)]'),
 ("        pool = [world for world in pool if world['level'] == selected_level]","",'''        if _gc_random_ground(match) and selected_level in _banned_levels(profile, match['id']):
            raise ValueError('所选地图已禁用，请先解除禁用或改为随机选图。')
'''),
 ("    enabled_pools = [pool - banned","",'''    if _gc_random_ground(mode):
        for level, row in levels.items():
            ranges = []
            for step in sorted(k for k, pool in by_rating.items() if level in pool):
                if not ranges or step != ranges[-1][1] + 1:
                    ranges.append([step, step])
                else:
                    ranges[-1][1] = step
            row['brRanges'] = [[modes.step_rating(i), modes.step_rating(j)] for i,j in ranges]
            row['brRangeText'] = ' / '.join(str(i) if i==j else f'{i} - {j}' for i,j in row['brRanges'])
'''),
 ("    if level and not any(row['id'] == level","",'''    if level and _gc_random_ground(modes.registry()[mode_id]) and level in _banned_levels(profile, mode_id):
        raise ValueError('所选地图已禁用，请先解除禁用。')
'''),
 ('    level=rng.choice(levels)','    level=rng.choice(levels)',level),
 ('    selected=copy.deepcopy(rng.choice(candidates))','    selected=copy.deepcopy(rng.choice(candidates))',selected)]),
 bridge:delta(lab/bridge,[("    return bool(doc.get('reactiveGui') or has_bullet_fallback(doc) or has_trial_ammo_sync(doc))",
 "    return bool(doc.get('reactiveGui') or has_bullet_fallback(doc) or has_trial_ammo_sync(doc))",
 "    return True  # GC102-001 always needs the offline purchase UI in the session"),
 ("    rgui = doc.get('reactiveGui') or {}",'',hook)])}
(root/'delta.json').write_text(json.dumps(dict(before=before,changes=changes,member=member,display=display),indent=2),encoding='utf8')
