from collections import deque

class NextNLinePrefetcher:
    def __init__(self, degree=3, base_unit=0x1000):
        self.degree = degree
        self.base_unit = base_unit

        self.last_address = 0x0

    def predict(self, pfn):
        next_addresses = []

        for i in range(1, self.degree + 1):
            next_address = pfn + (self.base_unit * i)
            next_addresses.append(next_address)

        return next_addresses

class BestOffsetPrefetcher:
    def __init__(self, 
                 degree=3, 
                 base_unit=0x1000, 
                 rrq_size=1024,
                 max_offset=128, 
                 max_score=32,
                 max_round=8):

        self.degree = degree
        self.base_unit = base_unit
        self.rrq_size = rrq_size
        self.max_offset = max_offset
        self.max_score = max_score
        self.max_round = max_round

        self.round = 0

        self.candidate_offsets = range(1, self.max_offset)
        self.score_borad = {offset: 0 for offset in self.candidate_offsets}

        self.best_offset = 1

        self.rrq_size = rrq_size
        self.rrq = deque(maxlen=self.rrq_size)
        self.rrq_dict = {}

    def train_round(self, pfn):
        for offset in self.candidate_offsets:
            test_pfn = pfn - (offset * self.base_unit)

            if test_pfn in self.rrq_dict:
                self.score_borad[offset] += 1

                if self.score_borad[offset] >= self.max_score:
                    self.best_offset = offset
                    break
    
    def reset_score_board(self):
        for offset in self.candidate_offsets:
            self.score_borad[offset] = 0

    def get_new_champion(self):
        self.best_offset = max(self.score_borad, key=self.score_borad.get)

    def train(self, pfn):
        curr_champion = self.best_offset

        self.train_round(pfn)
        self.round += 1

        if self.best_offset != curr_champion:
            self.reset_score_board()
            self.round = 0
            return

        if self.round > self.max_round:
            self.get_new_champion()
            self.reset_score_board()
            self.round = 0

        return

    def rrq_add_new(self, new):
        if len(self.rrq) >= self.rrq_size:
            old = self.rrq.popleft()
            self.rrq_dict[old] -= 1

            if self.rrq_dict[old] <= 0:
                del self.rrq_dict[old]

        self.rrq.append(new)
        self.rrq_dict[new] = self.rrq_dict.get(new, 0) + 1

    def predict(self, pfn):
        next_addresses = []

        self.train(pfn)

        for i in range(1, self.degree + 1):
            next_address = pfn + (self.best_offset * self.base_unit * i)
            next_addresses.append(next_address)

        return next_addresses


if __name__ == "__main__":
    #prefetcher = NextNLinePrefetcher()
    prefetcher = BestOffsetPrefetcher(base_unit=1, max_round=2)

    trace_phase1 = [10, 14, 18, 22, 26, 30, 34]
    trace_phase2 = [100, 102, 104, 106, 108, 110, 112, 114, 116]

    trace = trace_phase1 + trace_phase2

    for pfn in trace:
        next_addresses = prefetcher.predict(pfn)
        prefetcher.rrq_add_new(pfn)

        print(f"====== PFN-{pfn} ======")
        for address in next_addresses:
            print(f"Prefetched: {address:}")
