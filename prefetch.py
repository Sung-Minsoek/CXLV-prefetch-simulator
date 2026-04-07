class NextNLinePrefetcher:
    def __init__(self, degree=4, page_size=0x1000):
        self.degree = degree
        self.page_size = page_size

        self.last_address = 0x0

    def predict(self, pfn):
        next_addresses = []

        for i in range(1, self.degree + 1):
            next_address = pfn + (self.page_size * i)
            next_addresses.append(next_address)

        return next_addresses


if __name__ == "__main__":
    prefetcher = NextNLinePrefetcher()

    next_addresses = prefetcher.predict(0x1000)

    print(f"Prefetch: {next_addresses}")
