# GC102-020. Count starts, not settlements. An old unlabelled pending
# mission name alone cannot distinguish Ground AB, Ground RB and Night.
def _gc_family(level):
    return level.removesuffix('.bin').removesuffix('_snow')


def _gc_recent(profile, catalog):
    known = {}
    names = {}
    for world in catalog['maps']:
        if world['group'] != 'army' or world['difficulty'] != 'realistic':
            continue
        level = world['level']
        known[level] = _gc_family(level)
        if world.get('locName'):
            names.setdefault(world['locName'], set()).add(known[level])
    history = profile.get('battleHistory') or ()
    pending = profile.get('pendingBattles') or {}
    if not isinstance(history, (tuple, list)):
        history = ()
    if not isinstance(pending, dict):
        pending = {}
    starts = []
    seen = set()
    def consider(row, identity=None):
        if not isinstance(row, dict):
            return
        bid = row.get('id') or identity
        if isinstance(bid, str) and bid:
            if bid in seen:
                return
            seen.add(bid)
        active = row.get('active')
        active = active if isinstance(active, dict) else {}
        rules = row.get('modeRules') or active.get('modeRules')
        rules = rules if isinstance(rules, dict) else {}
        tags = [row.get('mode'), row.get('modeId'), row.get('playlistId'),
                rules.get('id'), rules.get('playlistId')]
        if not any(tags) or any(tag and tag not in ('offline_army_realistic', 'tank_realistic') for tag in tags):
            return
        if any(obj.get('eventId') or obj.get('nightBattle') or obj.get('cooperative')
               or 'customMode' in obj for obj in (row, rules, active)):
            return
        capabilities = rules.get('capabilities')
        if isinstance(capabilities, dict) and capabilities.get('nightBattle'):
            return
        world = rules.get('map')
        world = world if isinstance(world, dict) else {}
        level = row.get('level') or world.get('level')
        if level:
            if not isinstance(level, str) or level not in known:
                return
            family = known[level]
        else:
            name = row.get('missionLocName') or world.get('locName')
            if not isinstance(name, str) or len(names.get(name, ())) != 1:
                return
            family = next(iter(names[name]))
        stamp = row.get('startedAt') or active.get('startedAt') or row.get('leftAt') or row.get('endedAt') or 0
        if type(stamp) not in (float, int) or not 0 <= stamp < float('inf'):
            return
        starts.append((stamp, family))
    for row in history:
        consider(row)
    for key, row in pending.items():
        consider(row, key)
    starts.sort(key=lambda item: item[0])
    return {family for _, family in starts[-5:]}


def _gc_votes(profile, catalog, levels):
    # Split one location's weight across its eligible seasons. Preference
    # and mod votes are already encoded by repeated level IDs in levels.
    families = {level: _gc_family(level) for level in levels}
    counts = {}
    for family in families.values():
        counts[family] = counts.get(family, 0) + 1
    # GC102-002 applies its distance multiplier per vote immediately after
    # this step. Integer votes avoid a second draw and any rounding.
    from math import lcm
    recent = _gc_recent(profile, catalog) & counts.keys()
    common = lcm(*counts.values())
    if not recent and common == 1:
        return levels
    copies = {key: (common // count) * (5 if recent and key not in recent else 1)
              for key, count in counts.items()}
    return [level for level in levels for _ in range(copies[families[level]])]


# GC102-024. Keep local team 1. Only the authored sides change. This is
# called on the detached mission before its player stands are reserved.
def _gc_swap_native(world, match, rng, sizes, queued):
    enabled = (match.get('id'), match.get('group')) in (
        ('offline_army_realistic', 'army'), ('offline_aviation_realistic', 'aviation'))
    if (not enabled or match.get('difficulty') != 'realistic' or 'customMode' in match
            or match.get('playlistId') or match.get('nightBattle') or match.get('cooperative')
            or match.get('eventId') or match.get('bulletHell') or match.get('tokyo')
            or any(world.get(k) for k in ('escalation', 'layoutId', 'randomMissionResource', 'customFile', 'blueprint'))
            or not world.get('blueSpawnPoints') or not world.get('redSpawnPoints')):
        return
    if match['group'] == 'army':
        # A legal asymmetric room need not be legal in reverse. Never
        # introduce a standby queue solely because the side draw changed.
        reversed_world = dict(world, blueSpawnPoints=world['redSpawnPoints'], redSpawnPoints=world['blueSpawnPoints'])
        pair = sizes or (16, 16)
        if not (_ground_fits(reversed_world, *pair) or (queued and _can_queue_ground_spawns(reversed_world, *pair))):
            return
    if rng.randrange(2) != 1:
        return
    world['spawnSidesSwapped'] = True
    for a, b in (('blueSpawn', 'redSpawn'), ('blueSpawnPoints', 'redSpawnPoints')):
        world[a], world[b] = world[b], world[a]
    for key in ('airfields', 'helipads', 'carriers', 'returnPolicy', 'bombTargets', 'groundTargets'):
        pair = world.get(key)
        if isinstance(pair, dict):
            a, b = ('1', '2') if key in ('bombTargets', 'groundTargets') else ('t1', 't2')
            # Preserve absent keys on asymmetric carrier/land maps.
            left, right = pair.pop(a, None), pair.pop(b, None)
            if right is not None:
                pair[a] = right
            if left is not None:
                pair[b] = left
    # Native ground air/heli areas are resolved from the chosen T2 band
    # by the session builder, never from this level's T1-only defaults.
    world['airSpawn'] = world['blueSpawn'] if match['group'] == 'aviation' else None
    world['heliSpawn'] = None


