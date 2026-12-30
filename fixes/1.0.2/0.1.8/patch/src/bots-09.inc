    if gc_ordinary:
        if "gc014CapAt" in staged:
            start = staged["gc014CapAt"]
            gc_watch[bot["id"]] = dict(battle=active["id"], life=next_life, unit=staged["unit"],
                                        start=start, last=start, seen=False)
        if gc_watch:
            gc_original["gc014CapWatch"] = gc_watch
        else:
            gc_original.pop("gc014CapWatch", None)
