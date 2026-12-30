    if (state == 'banned' and _gc_random_ground(modes.registry()[mode_id])
            and battle_setup(profile, mode_id).get('level') == level):
        raise ValueError('这张地图已指定。请先切回随机地图，再禁用。')
