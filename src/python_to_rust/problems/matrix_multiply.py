import time


def lcg(seed, a=1664525, c=1013904223, m=2**32):
    value = seed
    while True:
        value = (a * value + c) % m
        yield value

def random_matrix(n, gen, min_val, max_val):
    span = max_val - min_val + 1
    return [[next(gen) % span + min_val for _ in range(n)] for _ in range(n)]


def multiply(a, b, n):
    result = [[0] * n for _ in range(n)]
    for i in range(n):
        row = result[i]
        for k in range(n):
            aik = a[i][k]
            bk = b[k]
            for j in range(n):
                row[j] += aik * bk[j]
    return result


# Parameters
n = 400           # Matrix dimension (n x n)
seed = 42         # Seed for the LCG
min_val = -10     # Minimum value of matrix entries
max_val = 10      # Maximum value of matrix entries

gen = lcg(seed)
a = random_matrix(n, gen, min_val, max_val)
b = random_matrix(n, gen, min_val, max_val)

# Timing the function
start_time = time.time()
c = multiply(a, b, n)
end_time = time.time()

checksum = sum(sum(row) for row in c)
print(f"Matrix Product Checksum ({n}x{n}):", checksum)
print(f"Execution Time: {end_time - start_time:.6f} seconds")
