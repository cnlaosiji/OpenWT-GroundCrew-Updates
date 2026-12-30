    # GC102-003: keep authored modes, explicit centered and fixed brackets untouched.
    gc_classic = None
    if centered and mode_id == 'offline_army_realistic' and mode.get('id') == mode_id and not mode.get('cooperative'):
        gc_config = matchmaking_config.group_config(options, group)
        if gc_config and gc_config['bracketMode'] == 'classic_random':
            gc_classic = gc_config
        if gc_classic or 'matchmakingConfig' not in options:
            centered = False
