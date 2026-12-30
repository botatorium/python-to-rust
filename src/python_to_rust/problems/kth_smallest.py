import time


def lcg(seed, a=1664525, c=1013904223, m=2**32):
    value = seed
    while True:
        value = (a * value + c) % m
        yield value


def partition(values, low, high):
    # Median-of-three pivot, moved to the end (Lomuto partition).
    mid = (low + high) // 2
    if values[mid] < values[low]:
        values[mid], values[low] = values[low], values[mid]
    if values[high] < values[low]:
        values[high], values[low] = values[low], values[high]
    if values[mid] < values[high]:
        values[mid], values[high] = values[high], values[mid]
    pivot = values[high]
    i = low
    for j in range(low, high):
        if values[j] < pivot:
            values[i], values[j] = values[j], values[i]
            i += 1
    values[i], values[high] = values[high], values[i]
    return i


def quickselect(values, k):
    """Return the element that would be at index k if values were sorted."""
    low, high = 0, len(values) - 1
    while True:
        if low == high:
            return values[low]
        p = partition(values, low, high)
        if p == k:
            return values[p]
        if k < p:
            high = p - 1
        else:
            low = p + 1


def total_kth_smallest(n, k, runs, initial_seed, min_val, max_val):
    total = 0
    seed_gen = lcg(initial_seed)
    span = max_val - min_val + 1
    for _ in range(runs):
        seed = next(seed_gen)
        gen = lcg(seed)
        values = [next(gen) % span + min_val for _ in range(n)]
        total += quickselect(values, k)
    return total


# Parameters
n = 200000        # Length of each random array
k = n // 2        # Index of the element to find (0-based median)
runs = 20         # Number of arrays
initial_seed = 42 # Initial seed for the LCG
min_val = -1000000
max_val = 1000000

# Timing the function
start_time = time.time()
result = total_kth_smallest(n, k, runs, initial_seed, min_val, max_val)
end_time = time.time()

print(f"Total K-th Smallest ({runs} runs):", result)
print(f"Execution Time: {end_time - start_time:.6f} seconds")
