import os
import argparse

from cache import *
from mapping import *
from prefetch import *

GB = 1 << 30
MB = 1 << 20
KB = 1 << 10

MEM_SIZE = 64 * GB
CACHE_SIZE = 4 * GB
WAYS = 4

BASE_PAGE = 4 * KB
HUGE_PAGE = 2 * MB
PAGE_SIZE = "Base"
#PAGE_SIZE = "Huge"

PREFETCH_DEGREE = 8
PREFETCHER_NAME = "NextNLine"
#PREFETCHER_NAME = "BestOffset"
#PREFETCHER_NAME = "Leap"

VP_ALIGN = None
VP_ALIGN = "Sort"
#VP_ALIGN = "Shuffled"

SHOW_HISTO = True
#SHOW_HISTO = False
HISTO_FEAT = "ALL"

DEBUG = False

LOGGING_PERIOD = 10000

RAND_SEED = 42

class MMU:
    def __init__(
            self, 
            memory_size, 
            cache_size, 
            page_size, 
            ways, 
            prefetch_degree,
            prefetcher_name):

        self.mt = MappingTable(memory_size, page_size, seed=RAND_SEED)

        self.cache = Cache(
                cache_size, BASE_PAGE, ways, prefetch_degree, prefetcher_name)
        
        self.offset_mask = page_size - 1

        # For debug and analysis
        self.hit_ratio_log = []

        self.pa_log = []
        self.va_log = []

    def get_vpn(self, va):
        return va & ~self.offset_mask
    
    def get_offset(self, va):
        return va & self.offset_mask

    def remove_base_page_offset(self, offset):
        return offset & ~(BASE_PAGE - 1)

    # Just do mapping VA-PA
    def mmap(self, va):
        vpn = self.get_vpn(va)
        mt_entry = self.mt.find(vpn)
        if mt_entry == None:
            self.mt.insert_table(vpn)

    def access(self, va, op):
        vpn = self.get_vpn(va)
        if DEBUG == True:
            self.va_log.append(vpn)

        offset = self.get_offset(va)
        offset = self.remove_base_page_offset(offset)

        mt_entry = self.mt.find(vpn)
        if mt_entry == None:        # Page Fault !!
            self.mt.insert_table(vpn)
            mt_entry = self.mt.find(vpn)

        pfn = mt_entry.pfn
        pfn = pfn + offset

        if DEBUG == True:
            self.pa_log.append(pfn)

        self.cache.access(pfn, op)

    def debug_logging_hit_ratio(self, nr_request):
        hit_ratio = self.cache.nr_hit / nr_request
        self.hit_ratio_log.append(hit_ratio)

    def debug_show_mapping_table(self, show_briefly=False):
        self.mt.debug_show_table(show_briefly)

    def debug_show_cache(self, va):
        vpn = va_mask(va)
        mt_entry = self.mt.find(vpn)
        if mt_entry == None:
            print("Error: No mapping 0x{va:x}")

        pfn = mt_entry.pfn

        self.cache.debug_show_cache_set(pfn)

    def debug_show_cache_all(self):
        self.cache.debug_show_cache_set_all()

    def debug_show_cache_total_performance(self):
        self.cache.debug_show_statistics_all()
        print(f"  Hit Ratio     :  {self.hit_ratio_log[-1]*100:.2f}%")

    def debug_show_log_hit_ratio(self):
        print("====== Hit Ratio ======")

        for index in range(len(self.hit_ratio_log)):
            hit_ratio = self.hit_ratio_log[index]
            print(f"{index * LOGGING_PERIOD}: {hit_ratio:.2f}")

    def debug_show_pa_log(self):
        n = 0

        print("====== PA Access Log ======")

        for pa in self.pa_log:
            if n == 5:
                print("")
                n = 0

            print(f"0x{pa:0>16x} ", end="")
            n += 1
 
    def debug_show_va_log(self):
        n = 0

        print("====== PA Access Log ======")

        for va in self.va_log:
            if n == 5:
                print("")
                n = 0

            print(f"0x{va:0>16x} ", end="")
            n += 1

    def debug_show_histogram(self, feature):
        if feature == "ALL":
            self.cache.debug_show_histogram_all()
        else:
            self.cache.debug_show_histogram(feature)

    def debug_save_histogram_csv(self, filename="cache_set_histogram.csv"):
        self.cache.debug_save_histogram_csv()


def parse(file_path):
    with open(file_path, 'r') as file:
        for line in file:
            row = line.strip().split()

            if len(row) >= 3:
                if "load_l3miss_dram" in line:
                    op = "read"
                elif "store_all" in line:
                    op = "write"
                else:
                    continue

                __addr = row[-1]

                try:
                    addr = int(__addr, 16)
                    yield addr, op
                except ValueError:
                    continue


def print_simulation_setting(file_path):
    print(f"====== Settings ======")
    print(f"  Workload   : {file_path}")
    print(f"  MEM Size   : {MEM_SIZE}")
    print(f"  Cache Size : {CACHE_SIZE}")
    print(f"  Ways       : {WAYS}")
    print(f"  Page Size  : {PAGE_SIZE}")
    print(f"  V-P Align  : {VP_ALIGN}")
    print(f"  Prefetcher : {PREFETCHER_NAME}")
    print(f"  Degree     : {PREFETCH_DEGREE}")
    print(f"  Seed       : {RAND_SEED}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("log_path", 
                        help="The path of trace log file")
    parser.add_argument("--page-size", choices=["Base", "Huge"], 
                        default="Base", help="Mapping size")
    parser.add_argument("--prefetcher", choices=["NextNLine", "BestOffset"], 
                        default="NextNLine", help="Prefetcher")
    parser.add_argument("--align", choices=["Sort", "Shuffled"],
                        default="Sort", help="Status of V-P align")

    args = parser.parse_args()

    log_path = os.path.abspath(args.log_path)

    PAGE_SIZE = args.page_size
    PREFETCHER_NAME = args.prefetcher
    VP_ALIGN = args.align

    print_simulation_setting(log_path)
    
    if PAGE_SIZE == "Base":
        mmu = MMU(MEM_SIZE, CACHE_SIZE, BASE_PAGE, WAYS, PREFETCH_DEGREE, PREFETCHER_NAME)
    else:
        mmu = MMU(MEM_SIZE, CACHE_SIZE, HUGE_PAGE, WAYS, PREFETCH_DEGREE, PREFETCHER_NAME)

    ''' Test '''
    nr_request = 0

    for va, op in parse(log_path):
        mmu.mmap(va)

    if VP_ALIGN:
        mmu.mt.sort_table()
        print("Sorting...")
        if VP_ALIGN == "Shuffled":
            mmu.mt.shuffle_all_table()
            print("Shuffling...")
    mmu.debug_show_mapping_table(show_briefly=True)
    #mmu.debug_show_mapping_table(show_briefly=False)

    for va, op in parse(log_path):
        nr_request += 1
        
        mmu.access(va, op)

        if nr_request % LOGGING_PERIOD == 1:
            mmu.debug_logging_hit_ratio(nr_request)

        #print(f"\rSimulating {nr_request}", end="")
    print("")
        
    mmu.debug_show_cache_total_performance()
    print("")
    #mmu.debug_show_cache_all()
    #mmu.debug_show_log_hit_ratio()
    #mmu.cache.debug_show_cache_status()
    #mmu.debug_show_pa_log()
    #mmu.debug_show_va_log()

    if SHOW_HISTO:
        #mmu.debug_show_histogram(HISTO_FEAT)
        mmu.debug_save_histogram_csv()
        print("Save Histogram Done")
    
    ''' Simulating Start '''
    #for addr in parse(log_path):
    #mmu.access(0x1000, "read")
    #mmu.access(0x2000, "read")
    #mmu.access(0x3000, "read")

    #mmu.debug_show_pa_log()
    #mmu.debug_show_va_log()
    
    #mmu.debug_show_mapping_table()
    #mmu.debug_show_cache(0x1000)
    #mmu.debug_show_cache(0x2000)
    #mmu.debug_show_cache(0x3000)

    #mmu.debug_show_cache_total_performance()

    ''' Mapping Start '''
    #mmu.mmap(0x1000)
    #mmu.mmap(0x2000)
    #mmu.mmap(0x3000)
    #mmu.mmap(0x4000)

    #mmu.debug_show_mapping_table()
