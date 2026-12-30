        if _gc_random_ground(match) and selected_level in _banned_levels(profile, match['id']):
            raise ValueError('所选地图已禁用，请先解除禁用或改为随机选图。')
