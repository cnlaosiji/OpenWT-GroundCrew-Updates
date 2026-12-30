    # GC102-032: check capacity before settlement; an existing roster identity takes no new slot.
    if ident in directory and not profile.get('squadron', {}).get('id'):
        entry = directory[ident]
        limit = entry.get('capacity')
        if limit is None:
            limit = 128
        members = entry['members']
        player = nickname_key(profile.get('name', ''))
        extra = not any(nickname_key(n) == player for n in members)
        if extra and len(members) >= limit:
            raise ValueError('联队人数已满。')
