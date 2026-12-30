    if tune_size:
        selected = copy.deepcopy(rng.choices(candidates, weights=[
            _gc_size_weight(m, size_rating) for m in candidates], k=1)[0])
    else:
        selected = copy.deepcopy(rng.choice(candidates))
