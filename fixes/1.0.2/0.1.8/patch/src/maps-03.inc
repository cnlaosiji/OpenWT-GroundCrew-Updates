    if level and _gc_random_ground(modes.registry()[mode_id]) and level in _banned_levels(profile, mode_id):
        raise ValueError('所选地图已禁用，请先解除禁用。')
