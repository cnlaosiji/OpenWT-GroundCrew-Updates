                # GC102-014: let an eligible guns-only fighter take the existing CAP task.
                if (cap_open and not pending and bot.get('era') in ('ww2', 'coldwar')
                        and unit.get('class') == 'exp_fighter' and (not task or category == 'fighter')
                        and air_bots.has_forward_gun(name, unit)
                        and not any(p['total_aam'] for p in air_bots.payloads(name))):
                    clean = air_bots._pick_guns_only_loadout(name)
                    if clean and not clean.get('customMounts'):
                        cap = next((p for p in _native_air_presets(name, True, include_custom=False)
                                    if p['weapon'] == clean['weapon'] and not p['aam'] and not p['groundAttack']), None)
                        if cap and not _player_only_choice(cap):
                            try:
                                cap['casAi'] = cas_loadouts.build_universal_cas_ai(
                                    name, cap, context=payload, tier=tier, forced_cap=True, era=bot['era'])
                            except ValueError:
                                pass
                            else:
                                if affordable(cap):
                                    gun_caps.append({**cap, 'role':response_role, 'antiAir':False})
