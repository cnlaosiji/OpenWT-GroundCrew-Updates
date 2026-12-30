    gc_mode = active['modeRules']
    gc_ordinary = (gc_mode.get('id') == 'offline_army_realistic' and 'customMode' not in gc_mode
                   and not gc_mode.get('eventId') and not gc_mode.get('cooperative') and not gc_mode.get('tokyo'))
    gc_watch = _gc014_observe(active, bot, payload, live, catalog) if gc_ordinary else {}
    gc_original = active
    if gc_ordinary:
        active = dict(active, gc014CapWatch=gc_watch)
