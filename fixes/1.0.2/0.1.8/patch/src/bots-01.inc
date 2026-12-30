    cap_open = (cap_open and cap_taken < enemy_air and not at_air_limit
                and not (type(live_cas) is int and 0 <= live_cas <= 64 and live_cas + cap_waiting >= wing_limit))
