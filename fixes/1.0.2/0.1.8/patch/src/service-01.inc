                # GC102-017: final paid RP includes the skill bonus, before vehicle efficiency.
                skill_rp = (breakdown or {}).get('skillBonus', {}).get('experience', 0)
                free_rp = integer(experience - skill_rp, 'battle free experience')
                balance = integer(profile.get('freeExperience', 0), 'free experience')
                free_rp = min(free_rp, profile_progression.MAX_NUMBER - balance)
                profile['freeExperience'] = integer(balance + free_rp, 'free experience')
                history['freeExperience'] = free_rp
