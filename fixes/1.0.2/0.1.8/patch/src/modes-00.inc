        self.gc_top = None
        if (match.get('aiRatingCenters') or {}).get('gcClassicRoom'):
            self.gc_top = rating_step(match['maxBattleRating'])
            self.gc_left = 4 - int(army == 1 and rating_step(match['battleRating']) == self.gc_top)
