    if _gc_random_ground(mode):
        for level, row in levels.items():
            ranges = []
            for step in sorted(k for k, pool in by_rating.items() if level in pool):
                if not ranges or step != ranges[-1][1] + 1:
                    ranges.append([step, step])
                else:
                    ranges[-1][1] = step
            row['brRanges'] = [[modes.step_rating(i), modes.step_rating(j)] for i,j in ranges]
            row['brRangeText'] = ' / '.join(str(i) if i==j else f'{i} - {j}' for i,j in row['brRanges'])
