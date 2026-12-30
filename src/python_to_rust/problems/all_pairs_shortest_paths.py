import time


def lcg(seed, a=1664525, c=1013904223, m=2**32):
    value = seed
    while True:
        value = (a * value + c) % m
        yield value


def random_graph(n, gen, min_val, max_val):
    span = max_val - min_val + 1
    dist = []
    for i in range(n):
        row = []
        for j in range(n):
            if i == j:
                row.append(0)
            else:
                row.append(next(gen) % span + min_val)
        dist.append(row)
    return dist


def floyd_warshall(dist, n):
    for k in range(n):
        for i in range(n):
            for j in range(n):
                if dist[i][k] + dist[k][j] < dist[i][j]:  # noqa: PLR1730 - keep the plain benchmark loop
                    dist[i][j] = dist[i][k] + dist[k][j]
    return dist


# Parameters
n = 450           # Number of vertices
seed = 42         # Seed for the LCG
min_val = 1       # Minimum edge weight
max_val = 100     # Maximum edge weight

gen = lcg(seed)
dist = random_graph(n, gen, min_val, max_val)

# Timing the function
start_time = time.time()
dist = floyd_warshall(dist, n)
end_time = time.time()

checksum = sum(sum(row) for row in dist)
print(f"All-Pairs Shortest Paths Checksum ({n} vertices):", checksum)
print(f"Execution Time: {end_time - start_time:.6f} seconds")
