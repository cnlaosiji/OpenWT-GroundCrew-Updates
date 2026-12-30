def _gc014_observe(active, bot, payload, live, catalog):
    # Lifetimes are scoped to this battle. Only new supplemental CAP gets a record.
    records = {}
    previous = active.get('gc014CapWatch') or {}
    if not isinstance(previous, dict) or not previous:
        return records
    now = payload.get('missionTime')
    reported = payload.get('friendlyCasInAir')
    for side in active['botPlan']['teams']:
        same = bot in side['players']
        known = sum(1 for p in side['players'] if live and p['id'] in live
                    and not p.get('isLocal') and not p.get('departed') and p.get('selectedRole') != 'nuclear'
                    and catalog.get(p['unit'], {}).get('shopGroup') == 'aviation')
        complete = (same and live and type(reported) is int and reported == known and 0 <= reported <= 64
                    and type(now) in (int, float) and 0 <= now <= 86400)
        for peer in side['players']:
            key = peer['id']
            old = previous.get(key)
            since = peer.get('gc014CapAt')
            if (peer is bot or not isinstance(old, dict) or peer.get('departed') or peer.get('isLocal')
                    or peer.get('selectedRole') != 'air_defense' or (peer.get('casAi') or {}).get('package') != cas_loadouts.CAP
                    or type(since) not in (int, float) or not 0 <= since <= 86400
                    or old.get('life') != peer['lifeIndex'] or old.get('unit') != peer['unit']
                    or old.get('battle') != active['id'] or old.get('start') != since):
                continue
            rec = records[key] = dict(old)
            if live is not None and key in live:
                rec['seen'] = True
                rec.pop('miss', None)
            if not same or rec.get('seen'):
                continue
            last = rec.get('last')
            if not complete or type(last) not in (int, float) or now < last or now < since + 8:
                rec.pop('miss', None)
                continue
            # Separate native reports, not wall time, retries or elapsed time alone.
            rec['last'] = now
            rec.setdefault('miss', now)
    return records


