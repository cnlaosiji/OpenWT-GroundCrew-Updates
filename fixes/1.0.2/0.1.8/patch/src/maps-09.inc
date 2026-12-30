    tune_size = (_gc_random_ground(match) and match.get('id') == 'offline_army_realistic' and not selected_level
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
