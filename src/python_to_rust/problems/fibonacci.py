import time


def fib(n):
    if n < 2:
        return n
    return fib(n - 1) + fib(n - 2)


# Parameters
n = 38  # Fibonacci index

# Timing the function
start_time = time.time()
result = fib(n)
end_time = time.time()

print(f"Fibonacci({n}):", result)
print(f"Execution Time: {end_time - start_time:.6f} seconds")
