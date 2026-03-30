class PhysicalMemBitmap:
    def __init__(self, memory_size, page_size):
        self.nr_frames = memory_size // page_size
        self.bitmap = 0

    def get_free_frame(self):
        for pfn in range(self.nr_frames):
            if not (self.bitmap & (1 << pfn)):
                return pfn

        return -1

    def alloc_frame(self, pfn):
        if not (self.bitmap & (1 << pfn)):
            self.bitmap = self.bitmap | (1 << pfn)
            return 0

        return -1

    def free_frame(self, pfn):
        self.bitmap = self.bitmap & ~(1 << pfn)
        return 0


class MappingTableEntry:
    def __init__(self):
        self.valid = False
        self.pa = 0x0

class MappingTable:
    def __init__(self, memory_size, page_size):
        self.memory_size = memory_size
        self.page_size = page_size
        self.table = {}
        self.bitmap = PhysicalMemBitmap(self.memory_size, self.page_size)
    
    def find(self, va):
        return self.table.get(va)

    def insert_table(self, va):
        # Get PFN, Make PA
        pfn = self.bitmap.get_free_frame()
        if pfn < 0 or self.bitmap.alloc_frame(pfn) < 0:
            return -1

        pa = pfn * self.page_size

        # Create new entry
        entry = MappingTableEntry()
        entry.valid = True
        entry.pa = pa

        # Insert to table
        self.table[va] = entry

        return 0

    def remove_table(self, va):
        entry = self.find(va)
        if not entry:
            return -1

        pa = entry.pa
        pfn = pa // self.page_size

        self.bitmap.free_frame(pfn)

        self.table.pop(va)

        return 0

    def swap_entry(self, va1, va2):
        self.table[va1], self.table[va2] = self.table[va2], self.table[va1]

    def shuffle_table(self):
        vas = sorted(list(self.table.keys()))

        for i in range(0, len(vas), 2):
            va1 = vas[i]
            va2 = vas[i + 1]

            self.swap_entry(va1, va2)

        return 0

    def debug_show_table(self):
        for va in sorted(self.table.keys()):
            entry = self.find(va)
            pa = entry.pa

            va_hex = f"0x{va:016X}"
            pa_hex = f"0x{pa:016X}"

            print(f"{va_hex} | {pa_hex}")


if __name__ == "__main__":
    mt = MappingTable(4096, 256)

    print("\ninsert test\n")
    
    for i in range(8):
        mt.insert_table(i*256)

    mt.debug_show_table()
    
    print("\nshuffle test\n")

    mt.shuffle_table()
    mt.debug_show_table()
