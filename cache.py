from prefetch import *

FLASH_READ_LATENCY = 20
FLASH_WRITE_LATENCY = 250
GB = 1 << 30
MB = 1 << 20

class CacheEntry:
    def __init__(self):
        self.valid = False
        self.dirty = False
        self.prefetched = False

        self.pfn = 0

        self.timestamp = 0

        # Add statistics for check performance

class Cache:
    def __init__(self, cache_size, page_size, ways, degree, prefetcher_name):
        self.cache_size = cache_size
        self.page_size = page_size
        self.ways = ways
        self.prefetch_degree = degree
        self.prefetcher_name = prefetcher_name

        self.nr_entry = self.cache_size // self.page_size
        self.nr_set = self.nr_entry // self.ways

        self.cache = [
            [CacheEntry() for _ in range(self.ways)] for _ in range(self.nr_set)
        ]

        self.set_info = [
            { 
              "nr_hit"  : 0, 
              "nr_miss"  : 0, 
              "nr_evict" : 0,
            } for _ in range(self.nr_set)
        ]

        # TODO: Select prefetch algorithm
        self.prefetcher = None
        if self.prefetcher_name == "NextNLine":
            self.prefetcher = NextNLinePrefetcher(self.prefetch_degree, self.page_size)
        elif self.prefetcher_name == "BestOffset":
            self.prefetcher = BestOffsetPrefetcher(self.prefetch_degree, self.page_size)
        elif self.prefetcher_name == "Leap":
            self.prefetcher = LeapPrefetcher(self.prefetch_degree, self.page_size)

        # For record timestamp
        self.current = 0

        # Statistics for System's overall performance
        # TODO: Merge to cache policy module.
        self.total_latency = 0

        self.nr_flash_read = 0
        self.nr_flash_write = 0
        self.nr_prefetch = 0
        self.nr_evict = 0

        self.nr_hit = 0
        self.nr_miss = 0
        self.nr_cache_pollution = 0

        assert self.nr_set & (self.nr_set - 1) == 0, "# of cache sets must be a power of 2."
        self.set_bit = self.nr_set.bit_length() - 1
        self.set_mask = (1 << self.set_bit) - 1
    
    def inc_set_nr_hit(self, index):
        self.set_info[index]["nr_hit"] += 1
    
    def inc_set_nr_miss(self, index):
        self.set_info[index]["nr_miss"] += 1

    def inc_set_nr_evict(self, index):
        self.set_info[index]["nr_evict"] += 1

    def find_free_entry(self, index):        
        for way in range(len(self.cache[index])):
            entry = self.cache[index][way]

            if (entry.valid == False):
                return entry

        return None
    
    def find_entry(self, index, pfn):
        for way in range(len(self.cache[index])):
            entry = self.cache[index][way]

            if (entry.pfn == pfn and entry.valid == True):
                return entry

        return None

    # Now only implement LRU eviction policy
    # TODO: Modularize cache management policy.
    def find_victim(self, index):
        oldest = None

        for way in range(len(self.cache[index])):
            entry = self.cache[index][way]

            #if entry.prefetched == True:
            #    return entry

            if oldest == None:
                oldest = entry
                continue

            if entry.timestamp < oldest.timestamp:
                oldest = entry
        
        return oldest
            

    def access(self, pfn, op):
        self.current += 1

        # TODO: Clean up PFN and PA conflict in code.
        frame = pfn // self.page_size
        #index = frame % self.nr_set         # Quick fix, variable name mismatch.
        index = (frame ^ (frame >> self.set_bit)) & self.set_mask       # XOR Hashing

        entry = self.find_entry(index, pfn)

        # In prefetching, but target address is already in cache, Just return.
        if op == "prefetch" and entry:
            return 0

        # Cache Miss 
        # TODO: Re-ordering the assign PA.
        if not entry:
            entry = self.find_free_entry(index)

            self.nr_miss += 1
            self.inc_set_nr_miss(index)
            
            if entry:
                entry.pfn = pfn
                entry.valid = True

            else:
                victim = self.find_victim(index)

                if victim.dirty == True:
                    self.nr_flash_write += 1
                    self.total_latency += FLASH_WRITE_LATENCY

                entry = victim

                entry.pfn = pfn
                entry.dirty = False
                entry.prefetched = False

                self.nr_evict += 1
                self.inc_set_nr_evict(index)

            if op == "read":
                self.nr_flash_read += 1
                self.total_latency += FLASH_READ_LATENCY

            if op == "prefetch":
                self.nr_prefetch += 1

            if self.prefetcher and not op == "prefetch":
                next_addresses = self.prefetcher.predict(pfn)
                for address in next_addresses:
                    self.access(address, "prefetch")
        else:
        # Cache Hit
            self.nr_hit += 1
            self.inc_set_nr_hit(index)

            if op != "prefetch" and entry.prefetched == True:
                entry.prefetched = False

                if self.prefetcher_name == "Leap":
                    self.prefetcher.inc_nr_prefetch_hit()

        entry.timestamp = self.current
        
        if op == "write":
            entry.dirty = True

        if op == "prefetch":
            entry.prefetched = True

        if self.prefetcher_name == "BestOffset":
            self.prefetcher.rrq_add_new(pfn)
        elif self.prefetcher_name == "Leap":
            self.prefetcher.ah_add_new(pfn)

        return 0
    
    def debug_show_cache_status(self):
        print(f"========= Cache =========")
        print(f" Size       :  {self.cache_size}")
        print(f" Page Size  :  {self.page_size}")
        print(f" Way        :  {self.ways}")
        print(f" Degree     :  {self.prefetch_degree}")
        print(f" # Entry    :  {self.nr_entry}")
        print(f" # Set      :  {self.nr_set}")

    def debug_show_cache_set(self, pfn):
        index = pfn % self.nr_set

        print(f"====== set-{index} ======")
        for way in range(len(self.cache[index])):
            entry = self.cache[index][way]

            flag_v = 'V' if entry.valid else '.'
            flag_d = 'D' if entry.dirty else '.'
            flag_p = 'P' if entry.prefetched else '.'

            print(f"entry-{way}: 0x{entry.pfn:x} {flag_v}{flag_d}{flag_p}")

    def debug_show_cache_set_all(self):
        for index in range(self.nr_set):
            __set = self.cache[index]

            for way in range(len(__set)):
                entry = self.cache[index][way]

                if not entry.valid:
                    continue

                flag_v = 'V' if entry.valid else '.'
                flag_d = 'D' if entry.dirty else '.'
                flag_p = 'P' if entry.prefetched else '.'

                print(f"SET-{index}) {way}: 0x{entry.pfn:x} {flag_v}{flag_d}{flag_p}")

    def debug_show_statistics_all(self):
        print("====== Cache Statistics ======")
        print(f"  # Flash Read  :  {self.nr_flash_read}")
        print(f"  # Flash Write :  {self.nr_flash_write}")
        print(f"  # Prefetch    :  {self.nr_prefetch}")
        print(f"  # Evict       :  {self.nr_evict}")
        print(f"  # Hit         :  {self.nr_hit}")
        print(f"  Total Latency :  {self.total_latency}")

    def debug_show_histogram(self, feature):
        print(f"====== Histogram {feature} ======")

        print(f"Set_Index\t{feature}")
        for index in range(self.nr_set):
            print(f"{index}\t{self.set_info[index][feature]}")
 
    def debug_show_histogram_all(self):
        print(f"====== Histogram ALL ======")

        print(f"Set_Index\tHit\tMiss\tEvict")
        for index in range(self.nr_set):
            print(f"{index}\t{self.set_info[index]['nr_hit']}\t{self.set_info[index]['nr_miss']}\t{self.set_info[index]['nr_evict']}")

    def debug_save_histogram_csv(self, filename="cache_set_distribution.csv"):
        with open(filename, 'w') as f:
            f.write("Set_Index,Hit,Miss,Evict\n")

            for index in range(self.nr_set):
                hit = self.set_info[index]['nr_hit']
                miss = self.set_info[index]['nr_miss']
                evict = self.set_info[index]['nr_evict']

                f.write(f"{index},{hit},{miss},{evict}\n")


if __name__ == "__main__":
    
    """ Basic test """
    """
    cache_size = 4 * GB
    c = Cache(cache_size, 0x1000, 4)

    c.access(0x1000, "read")
    c.access(0x18000, "read")
    c.access(0x7555000, "read")

    c.access(0x18000, "write")

    c.debug_show_cache_set(0x18000)
    print(f"Latency: {c.total_latency}")
    """

    """ ================================ """
    """ Eviction test """
    """
    cache_size = 0x4000000
    c = Cache(cache_size, 0x1000, 4)

    c.access(0x1000, "read")
    c.access(0x2000, "read")
    c.access(0x3000, "read")
    c.access(0x4000, "read")
    c.debug_show_cache_set(0x4000)
    """

    """ Will evict PA:0x1000 """
    """
    c.access(0x5000, "read")
    c.debug_show_cache_set(0x5000)
    """

    """ Will evict PA:0x3000 """
    """
    c.access(0x2000, "read")        # Hit
    c.access(0x1000, "read")
    c.debug_show_cache_set(0x1000)
    """

    """ x6 Flash read """
    """
    print(f"# Flash read: {c.nr_flash_read}")
    """

    """ Write test """
    """
    c.access(0x1000, "write")
    
    c.access(0x2000, "read")        # Hit
    c.access(0x5000, "read")        # Hit
    c.access(0x4000, "read")        # Hit
    
    c.debug_show_cache_set(0x1000)
    """

    """ x1 Flash write """
    """
    c.access(0x3000, "read")
    print(f"# Flash write: {c.nr_flash_write}")
    print(f"Latency of Flash read: {c.nr_flash_read * FLASH_READ_LATENCY}")
    print(f"Latency of Flash write: {c.nr_flash_write * FLASH_WRITE_LATENCY}")
    print(f"Latency: {c.total_latency}")
    """

    """ Prefetch test """
    cache_size = 1 * MB
    c = Cache(cache_size, 0x1000, 4, 8, "NextNLine")

    c.access(0x0000, "read")

    c.debug_show_cache_set(0x0000)
    c.debug_show_cache_set(0x1000)
    c.debug_show_cache_set(0x2000)

    c.debug_show_statistics_all()
    c.debug_show_cache_set_all()
    c.debug_show_histogram("nr_evict")
