        if self.gc_top is not None and self.gc_left == 0:
            pool = [n for n in pool if rating_step(rating_of(n)) < self.gc_top]
            if not pool:
                raise ValueError('当前阵营没有可用于补齐非顶档名额的载具')
