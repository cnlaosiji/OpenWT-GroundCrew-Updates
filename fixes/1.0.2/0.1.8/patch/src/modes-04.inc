    if gc_classic:
        # Keep explicit side ratios, but anchor every lineup (including aircraft) to this room.
        mode['aiRatingCenters'] = dict(army=br, aviation=br, helicopters=br, gcClassicRoom=True)
        mode['sideBrackets'] = {
            side: dict(lower=lower, upper=ceiling, lowerStep=rating_step(lower),
                       upperStep=ceiling_step, ratioWeights=dict(gc_classic[key]), customAbsolute=False)
            for side, key in (('1', 'allyRatioWeights'), ('2', 'enemyRatioWeights'))}
