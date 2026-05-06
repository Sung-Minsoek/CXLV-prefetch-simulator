from collections import deque

import random

class PhysicalMemBitmap:
    def __init__(self, memory_size, page_size):
        self.free_frames = deque(range(0, memory_size, page_size))

    def get_free_frame(self):
        if self.free_frames:
            return self.free_frames.popleft()

        return -1

    def free_frame(self, pfn):
        self.free_frames.append(pfn)
        return 0

class MappingTableEntry:
    def __init__(self):
        self.valid = False
        self.pfn = 0x0

class MappingTable:
    def __init__(self, memory_size, page_size, seed=42):
        self.memory_size = memory_size
        self.page_size = page_size
        self.table = {}
        self.bitmap = PhysicalMemBitmap(self.memory_size, self.page_size)
    
        self.random = random.Random(seed)

    def find(self, vpn):
        return self.table.get(vpn)

    def insert_table(self, vpn):
        # Get PFN, Make PA
        pfn = self.bitmap.get_free_frame()
        if pfn < 0:
            return -1

        # Create new entry
        entry = MappingTableEntry()
        entry.valid = True
        entry.pfn = pfn

        # Insert to table
        self.table[vpn] = entry

        return 0

    def remove_table(self, vpn):
        entry = self.find(vpn)
        if not entry:
            return -1

        pfn = entry.pfn
        pfn = pfn // self.page_size

        self.bitmap.free_frame(pfn)

        self.table.pop(vpn)

        return 0

    def sort_table(self):
        sorted_vpns = sorted(list(self.table.keys()))
        entries = list(self.table.values())

        self.table = dict(zip(sorted_vpns, entries))


    def swap_entry(self, vpn1, vpn2):
        self.table[vpn1], self.table[vpn2] = self.table[vpn2], self.table[vpn1]

    def shuffle_adjacent_table(self):
        vpns = sorted(list(self.table.keys()))

        for i in range(0, len(vpns), 2):
            vpn1 = vpns[i]

            if i+2 > len(vpns):
                break

            vpn2 = vpns[i + 1]

            self.swap_entry(vpn1, vpn2)

        return 0

    def shuffle_all_table(self):
        vpns = list(self.table.keys())
        pfns = list(self.table.values())

        self.random.shuffle(pfns)

        for i, vpn in enumerate(vpns):
            self.table[vpn] = pfns[i]

    def debug_show_table(self, show_briefly=False):

        nr_maps = len(self.table.keys())
        address_space = nr_maps * self.page_size
        size = "B"

        if address_space // (1 << 30) > 0:
            address_space = address_space / (1 << 30)
            size = "GB"
        elif address_space // (1 << 20) > 0:
            address_space = address_space / (1 << 20)
            size = "MB"
        else:
            address_space = address_space / (1 << 10)
            size = "KB"

        print("====== Mapping Table ======")
        print(f" # mappings :  {len(self.table.keys())}")
        print(f" Size AS    :  {address_space:.3f} {size}")

        if show_briefly:
            return

        for vpn, entry in self.table.items():
            pfn = entry.pfn

            #vpn_hex = f"0x{vpn:016X}"
            #pfn_hex = f"0x{pfn:016X}"

            print(f"0x{vpn:x} | 0x{pfn:x}")


if __name__ == "__main__":
    mem_size = 100 << 10

    mt = MappingTable(mem_size, 0x1000)

    print("\ninsert test\n")
    
    for i in range(8):
        mt.insert_table(i*0x1000+0x7f20000)
        print(f"0x{i*0x1000+0x7f20000:x}: 0x{mt.find(i*0x1000+0x7f20000).pfn:x}")

    print(f"0x{17*0x1000+0x7f20000:x}: {mt.find(17*0x1000+0x7f20000)}\n")
    
    mt.debug_show_table()

    print("\nshuffle test\n")

    mt.shuffle_all_table()
    mt.debug_show_table(show_briefly=False)
