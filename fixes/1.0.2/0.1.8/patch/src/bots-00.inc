    # GC102-014 R3. One extra gun patrol per live hostile air contact.
    enemy_air = payload.get("enemyAirCount")
    cap_open = (defense and type(enemy_air) is int and 1 <= enemy_air <= 64
                and mode.get("id") == "offline_army_realistic" and "customMode" not in mode
                and not mode.get("eventId") and not mode.get("cooperative") and not mode.get("tokyo"))
    cap_taken = cap_waiting = 0
    if mode.get("id") == "offline_army_realistic" and "customMode" not in mode:
        now = payload.get("missionTime")
        for peer in team["players"]:
            if peer is bot or peer.get("departed") or peer.get("isLocal"):
                continue
            plan = peer.get("pendingTransition") or {}
            reserved = (plan.get("fromLife") == peer.get("lifeIndex") and plan.get("fromUnit") == peer.get("unit")
                        and (plan.get("casAi") or {}).get("package") == cas_loadouts.CAP
                        and catalog.get(plan.get("unit"), {}).get("shopGroup") == "aviation")
            flying = ((peer.get("casAi") or {}).get("package") == cas_loadouts.CAP
                      and catalog.get(peer.get("unit"), {}).get("shopGroup") == "aviation"
                      and peer.get("selectedRole") != "nuclear")
            if not (reserved or flying):
                continue
            absent = live is not None and peer["id"] not in live
            track = (active.get("gc014CapWatch") or {}).get(peer["id"]) or {}
            miss = track.get("miss")
            if (flying and not reserved and absent and not track.get("seen")
                    and type(now) in (int, float) and track.get("last") == now
                    and type(miss) in (int, float) and now - miss >= 8.0):
                occupied = max(0, occupied - 1)
                continue
            cap_taken += 1
            cap_waiting += int(reserved or absent)
