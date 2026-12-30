    strike_names = {c["unit"] for c in air}
    air.extend(c for c in gun_caps if c["unit"] not in strike_names)
