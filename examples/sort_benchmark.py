"""Benchmark different sorting approaches."""
import random

data = list(range(10000))
random.shuffle(data)

def bench_sorted_builtin():
    sorted(data)

def bench_sort_copy():
    d = data[:]
    d.sort()

def bench_reversed():
    list(reversed(data))
