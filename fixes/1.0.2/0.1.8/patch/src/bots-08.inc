        if (gc_ordinary and (choice.get("casAi") or {}).get("package") == cas_loadouts.CAP
                and choice.get("role") == "air_defense" and type(payload.get("missionTime")) in (int, float)
                and 0 <= payload["missionTime"] <= 86400):
            staged["gc014CapAt"] = payload["missionTime"]
