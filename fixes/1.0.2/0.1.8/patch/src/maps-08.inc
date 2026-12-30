
        if (_gc_random_ground(match) and match['id'] == 'offline_army_realistic'
                and not match.get('playlistId')):
            levels = _gc_votes(profile, catalog, levels)