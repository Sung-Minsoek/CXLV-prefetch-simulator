from collections import deque
from itertools import islice

import math

class NextNLinePrefetcher:
    def __init__(self, degree=4, base_unit=0x1000):
        self.degree = degree
        self.base_unit = base_unit

        self.last_address = 0x0

    def predict(self, pfn):
        next_addresses = []

        for i in range(1, self.degree):
            next_address = pfn + (self.base_unit * i)
            next_addresses.append(next_address)

        return next_addresses

class BestOffsetPrefetcher:
    def __init__(self, 
                 degree=4, 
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

        for i in range(1, self.degree):
            next_address = pfn + (self.best_offset * self.base_unit * i)
            next_addresses.append(next_address)

        return next_addresses

class LeapPrefetcher:
    def __init__(self,
                 base_degree=4,
                 base_unit=0x1000,
                 ah_size=39,
                 max_degree=16,
                 n_split=8,
                 skip_until=4):
        self.base_unit = base_unit
        self.ah_size = ah_size
        self.max_degree = max_degree
        self.n_split = n_split

        self.last_address = 0

        self.skip_until = skip_until
        self.nr_skip_prefetching = 0
        
        self.nr_prefetch = 0
        self.nr_prefetch_hit = 0
        self.last_nr_prefetch_hit = 0

        self.base_degree = base_degree         # Use only no prefeched and no prefetch hit
        self.inital_degree = 1
        self.last_degree = 0

        self.last_stride = 0

        self.ah = deque(maxlen=self.ah_size)
        
    def inc_nr_prefetch(self):
        self.nr_prefetch += 1

    def inc_nr_prefetch_hit(self):
        self.nr_prefetch_hit += 1

    def ah_add_new(self, pfn):
        stride = (pfn - self.last_address) // self.base_unit
        self.last_address = pfn

        if len(self.ah) >= self.ah_size:
            self.ah.popleft()

        self.ah.append(stride)

    def get_degree(self):
        prefetch_hits = self.nr_prefetch_hit - self.last_nr_prefetch_hit

        # No hit after last prefetching
        if prefetch_hits == 0:
            degree = self.inital_degree
        else:
            degree = pow(2, math.ceil(math.log2(prefetch_hits + 1)))

        degree = min(degree, self.max_degree)
        
        if degree < self.last_degree // 2:
            degree = self.last_degree // 2

        if degree == 1:
            self.nr_skip_prefetching += 1

            if self.nr_skip_prefetching > self.skip_until:
                degree = self.base_degree

        self.last_degree = degree

        return degree

    def boyer_moore_voting(self, window_size):
        end = len(self.ah)
        start = end - window_size - 1

        vote = 0
        candidate = 0

        for stride in islice(self.ah, start, end):
            if vote == 0:
                candidate = stride

            if candidate == stride:
                vote += 1
            else:
                vote -= 1

        for stride in islice(self.ah, start, end):
            if candidate == stride:
                vote += 1

        return candidate, vote

    def find_trend(self):
        major_d = 0
        window_size = self.ah_size // self.n_split

        while True:
            if window_size >= len(self.ah):
                break

            candidate, vote = self.boyer_moore_voting(window_size)

            # The candidate is major OR already lookup all access history
            if vote > (window_size // 2):
                major_d = candidate
                break

            window_size = window_size * 2 + 1

        return major_d

    def predict(self, pfn):
        next_addresses = []

        degree = self.get_degree()
        stride = self.find_trend()

        # No major stride
        if stride == 0:
            stride = self.last_stride
        else:
            self.last_stride = stride

        if stride == 0:
            return next_addresses

        for i in range(1, degree):
            next_address = pfn + (stride * self.base_unit * i)
            next_addresses.append(next_address)
            self.inc_nr_prefetch()

        return next_addresses


if __name__ == "__main__":
    #prefetcher = NextNLinePrefetcher()
    #prefetcher = BestOffsetPrefetcher(base_unit=1, max_round=2)
    prefetcher = LeapPrefetcher(base_unit=1)

    trace_phase1 = [10, 14, 18, 22, 26, 30, 34]
    trace_phase2 = [100, 102, 104, 106, 108, 110, 112, 114, 116]

    trace = trace_phase1 + trace_phase2

    prefetched = []

    prev = 0

    for pfn in trace:
        if pfn in prefetched:
            prefetcher.inc_nr_prefetch_hit()

        next_addresses = prefetcher.predict(pfn)

        for prefetch in next_addresses:
            if not prefetch in prefetched:
                prefetched.append(prefetch)

        prefetcher.ah_add_new(pfn)

        print(f"====== PFN-{pfn} ======")
        for address in next_addresses:
            print(f"Prefetched: {address:}")

    print(prefetcher.ah)
    print(prefetcher.nr_prefetch_hit)
