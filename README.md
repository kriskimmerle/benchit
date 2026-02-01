# benchit

**Python Code Benchmarking Tool** — Compare code snippets side-by-side with statistical analysis, relative performance, memory profiling, and markdown output.

Zero dependencies. Pure Python stdlib. Single file.

## Why?

- `timeit` is bare-bones — no comparison, no statistics, no formatting
- `pyperf` requires installation and complex setup
- No zero-dep CLI tool lets you quickly compare snippets and get a markdown table for your PR

**benchit** gives you `timeit` on steroids: auto-calibration, side-by-side comparison with relative performance ("1.5x slower"), statistical analysis (mean/median/stdev), memory profiling, and markdown output — all in a single file with zero dependencies.

## Install

```bash
curl -O https://raw.githubusercontent.com/kriskimmerle/benchit/main/benchit.py
chmod +x benchit.py
```

No dependencies. Works with Python 3.7+.

## Usage

### Compare Snippets

```bash
benchit "sum(range(1000))" "sum(list(range(1000)))"
```

```
[Snippet 1]
  Code: sum(range(1000))
  Mean:   5.93 µs
  ★ Fastest

[Snippet 2]
  Code: sum(list(range(1000)))
  Mean:   7.00 µs
  1.18x slower

── Comparison ──
  Snippet 1    5.929 µs ████████████████████ fastest
  Snippet 2    7.002 µs ███████████████████████ 1.18x
```

### Named Snippets

```bash
benchit "sum(range(1000))" "sum(list(range(1000)))" -n range-sum -n list-sum
```

### Setup Code

```bash
benchit --setup "import json; data={'key': [1,2,3]}" \
  "json.dumps(data)" "str(data)" \
  -n json -n str
```

### Markdown Output

```bash
benchit "sum(range(1000))" "sum(list(range(1000)))" --markdown
```

| Name | Mean | Median | Min | Max | StdDev | Relative |
| --- | --- | --- | --- | --- | --- | --- |
| `Snippet 1` | 5.929 µs | 5.916 µs | 5.862 µs | 5.995 µs | 57.3 ns | **fastest** |
| `Snippet 2` | 7.002 µs | 7.002 µs | 6.948 µs | 7.039 µs | 44.8 ns | 1.18x |

### Memory Profiling

```bash
benchit "sum(range(10000))" "[x**2 for x in range(10000)]" --memory
```

Shows peak memory usage alongside timing.

### Benchmark Files

```python
# benchmarks.py
import random

data = list(range(10000))
random.shuffle(data)

def bench_sorted():
    sorted(data)

def bench_sort_copy():
    d = data[:]
    d.sort()

def bench_reversed():
    list(reversed(data))
```

```bash
benchit --file benchmarks.py
```

Functions named `bench_*` are benchmarks. Top-level imports and assignments become shared setup code.

### JSON Output

```bash
benchit "sum(range(1000))" --json
```

Structured JSON with all timing data, statistics, and comparison. Perfect for CI/CD tracking.

### Tuning

```bash
# More repeat runs for better statistics
benchit "sum(range(1000))" -r 20

# Fixed iteration count
benchit "sum(range(1000))" --number 1000000

# More warmup
benchit "sum(range(1000))" -w 3
```

## Features

- **Auto-calibration** — Automatically determines iteration count for accurate timing
- **Statistical analysis** — Mean, median, min, max, standard deviation
- **Relative comparison** — "1.5x slower" with visual bar chart
- **Memory profiling** — Peak memory via `tracemalloc` (`--memory`)
- **Markdown tables** — Copy-paste into PRs and docs (`--markdown`)
- **JSON output** — Structured data for automation (`--json`)
- **Benchmark files** — Define `bench_*` functions in Python files (`--file`)
- **Setup code** — Shared initialization (`--setup`)
- **Warmup runs** — Discard cold-start timing (`--warmup`)
- **Named snippets** — Label your benchmarks (`-n`)

## CLI Reference

```
benchit [OPTIONS] [SNIPPETS...]

Arguments:
  SNIPPETS            Code snippets to benchmark

Options:
  -n, --name NAME     Name for snippet (by position, repeatable)
  -s, --setup CODE    Setup code run before each benchmark
  -f, --file FILE     Benchmark file (functions named bench_*)
  --number N          Iterations per run (auto-calibrated if omitted)
  -r, --repeat N      Repeat runs (default: 5)
  -w, --warmup N      Warmup runs (default: 1)
  -m, --memory        Measure peak memory usage
  --markdown          Markdown table output
  --json              JSON output
  -q, --quiet         Minimal output
  --version           Show version
  -h, --help          Show help
```

## License

MIT
