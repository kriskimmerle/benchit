#!/usr/bin/env python3
"""benchit - Python Code Benchmarking Tool

Compare Python code snippets side-by-side with statistical analysis,
relative performance, memory profiling, and markdown output.

Usage:
    benchit "sum(range(1000))" "sum(list(range(1000)))"
    benchit -n "list-comp" "[x*2 for x in range(1000)]" -n "map" "list(map(lambda x: x*2, range(1000)))"
    benchit --file benchmarks.py
    benchit "sorted(data)" --setup "import random; data=random.sample(range(10000),10000)"
    benchit "sum(range(1000))" --markdown
    benchit "sum(range(1000))" --json
    benchit "sum(range(1000))" --memory

Author: github.com/kriskimmerle
License: MIT
"""

__version__ = "1.0.0"

import argparse
import gc
import json
import math
import os
import statistics
import sys
import textwrap
import time
import timeit
import tracemalloc

# ── ANSI colors ────────────────────────────────────────────────────────────

class C:
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    MAGENTA = "\033[95m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RESET = "\033[0m"

NO_COLOR = os.environ.get("NO_COLOR") is not None or not sys.stdout.isatty()
if NO_COLOR:
    for attr in ("RED", "GREEN", "YELLOW", "BLUE", "CYAN", "MAGENTA", "BOLD", "DIM", "RESET"):
        setattr(C, attr, "")


# ── Benchmarking ──────────────────────────────────────────────────────────

def benchmark_snippet(code, setup="pass", number=None, repeat=5, warmup=1):
    """Benchmark a code snippet and return timing statistics."""
    # Compile to check for syntax errors early
    try:
        compile(code, "<snippet>", "exec")
    except SyntaxError as e:
        return {"error": f"Syntax error: {e}"}

    if setup != "pass":
        try:
            compile(setup, "<setup>", "exec")
        except SyntaxError as e:
            return {"error": f"Setup syntax error: {e}"}

    timer = timeit.Timer(code, setup=setup)

    # Auto-calibrate number if not specified
    if number is None:
        try:
            number = _auto_number(timer)
        except Exception as e:
            return {"error": f"Execution error: {e}"}

    # Warmup runs
    for _ in range(warmup):
        try:
            timer.timeit(number=max(1, number // 10))
        except Exception as e:
            return {"error": f"Execution error during warmup: {e}"}

    # Actual benchmark
    gc_was_enabled = gc.isenabled()
    gc.disable()
    try:
        raw_times = timer.repeat(repeat=repeat, number=number)
    except Exception as e:
        return {"error": f"Execution error: {e}"}
    finally:
        if gc_was_enabled:
            gc.enable()

    # Per-iteration times (seconds)
    times = [t / number for t in raw_times]

    result = {
        "times": times,
        "number": number,
        "repeat": repeat,
        "mean": statistics.mean(times),
        "median": statistics.median(times),
        "min": min(times),
        "max": max(times),
        "stdev": statistics.stdev(times) if len(times) > 1 else 0.0,
        "total_iterations": number * repeat,
    }

    return result


def benchmark_memory(code, setup="pass"):
    """Measure peak memory usage of a code snippet."""
    try:
        compile(code, "<snippet>", "exec")
    except SyntaxError as e:
        return {"error": f"Syntax error: {e}"}

    ns = {}
    if setup != "pass":
        exec(compile(setup, "<setup>", "exec"), ns)

    tracemalloc.start()
    try:
        exec(compile(code, "<snippet>", "exec"), ns)
        current, peak = tracemalloc.get_traced_memory()
    except Exception as e:
        tracemalloc.stop()
        return {"error": f"Execution error: {e}"}
    finally:
        tracemalloc.stop()

    return {
        "current_bytes": current,
        "peak_bytes": peak,
        "current_human": _format_bytes(current),
        "peak_human": _format_bytes(peak),
    }


def _auto_number(timer, target_time=0.2):
    """Auto-calibrate the number of iterations to get reasonable timing."""
    for exp in range(0, 12):
        number = 10 ** exp
        t = timer.timeit(number=number)
        if t >= target_time:
            return number
    return 10 ** 7  # cap


# ── Formatting Helpers ────────────────────────────────────────────────────

def _format_time(seconds):
    """Format a time duration to human-readable string."""
    if seconds >= 1.0:
        return f"{seconds:.3f} s"
    elif seconds >= 1e-3:
        return f"{seconds * 1e3:.3f} ms"
    elif seconds >= 1e-6:
        return f"{seconds * 1e6:.3f} µs"
    else:
        return f"{seconds * 1e9:.3f} ns"


def _format_bytes(nbytes):
    """Format bytes to human-readable string."""
    if nbytes >= 1024 * 1024:
        return f"{nbytes / (1024 * 1024):.2f} MB"
    elif nbytes >= 1024:
        return f"{nbytes / 1024:.2f} KB"
    else:
        return f"{nbytes} B"


def _format_code_label(code, max_len=40):
    """Truncate code for display."""
    code = code.strip().replace("\n", "; ")
    if len(code) > max_len:
        return code[:max_len - 3] + "..."
    return code


# ── Output Formatters ─────────────────────────────────────────────────────

def format_text(benchmarks, show_memory=False):
    """Format benchmark results as colored text."""
    lines = []
    lines.append(f"\n{C.BOLD}benchit v{__version__}{C.RESET} — Python Code Benchmarking Tool\n")

    if not benchmarks:
        lines.append("No benchmarks to run.")
        return "\n".join(lines)

    # Find fastest for comparison
    valid = [b for b in benchmarks if "error" not in b.get("timing", {})]
    fastest_mean = min((b["timing"]["mean"] for b in valid), default=None) if valid else None

    for i, bench in enumerate(benchmarks):
        name = bench.get("name", f"Snippet {i+1}")
        code = bench["code"]
        timing = bench.get("timing", {})
        memory = bench.get("memory")

        lines.append(f"{C.BOLD}{C.CYAN}[{name}]{C.RESET}")
        lines.append(f"  {C.DIM}Code:{C.RESET} {_format_code_label(code, 60)}")

        if "error" in timing:
            lines.append(f"  {C.RED}Error: {timing['error']}{C.RESET}\n")
            continue

        mean = timing["mean"]
        median = timing["median"]
        stdev = timing["stdev"]
        mn = timing["min"]
        mx = timing["max"]

        lines.append(f"  {C.BOLD}Mean:{C.RESET}   {_format_time(mean)}")
        lines.append(f"  {C.DIM}Median:{C.RESET} {_format_time(median)}")
        lines.append(f"  {C.DIM}Min:{C.RESET}    {_format_time(mn)}")
        lines.append(f"  {C.DIM}Max:{C.RESET}    {_format_time(mx)}")
        lines.append(f"  {C.DIM}StdDev:{C.RESET} {_format_time(stdev)}")
        lines.append(f"  {C.DIM}Runs:{C.RESET}   {timing['repeat']} × {timing['number']:,} iterations")

        # Relative comparison
        if fastest_mean and fastest_mean > 0 and len(valid) > 1:
            ratio = mean / fastest_mean
            if ratio <= 1.01:
                lines.append(f"  {C.GREEN}★ Fastest{C.RESET}")
            else:
                lines.append(f"  {C.YELLOW}{ratio:.2f}x slower{C.RESET}")

        # Memory
        if show_memory and memory:
            if "error" in memory:
                lines.append(f"  {C.RED}Memory error: {memory['error']}{C.RESET}")
            else:
                lines.append(f"  {C.DIM}Memory:{C.RESET} {memory['peak_human']} peak")

        lines.append("")

    # Summary comparison table
    if len(valid) > 1:
        lines.append(f"{C.BOLD}── Comparison ──{C.RESET}")
        sorted_benchmarks = sorted(valid, key=lambda b: b["timing"]["mean"])
        fastest = sorted_benchmarks[0]
        for b in sorted_benchmarks:
            name = b.get("name", "?")
            mean = b["timing"]["mean"]
            ratio = mean / fastest["timing"]["mean"] if fastest["timing"]["mean"] > 0 else 1.0
            bar_len = min(40, max(1, int(ratio * 20)))
            bar = "█" * bar_len
            if ratio <= 1.01:
                color = C.GREEN
                tag = "fastest"
            elif ratio < 1.5:
                color = C.YELLOW
                tag = f"{ratio:.2f}x"
            else:
                color = C.RED
                tag = f"{ratio:.2f}x"
            lines.append(f"  {name:20s} {_format_time(mean):>12s} {color}{bar} {tag}{C.RESET}")
        lines.append("")

    return "\n".join(lines)


def format_markdown(benchmarks, show_memory=False):
    """Format benchmark results as a markdown table."""
    lines = []
    lines.append("## Benchmark Results\n")
    lines.append(f"*Generated by benchit v{__version__}*\n")

    # Table header
    headers = ["Name", "Mean", "Median", "Min", "Max", "StdDev", "Relative"]
    if show_memory:
        headers.append("Peak Memory")
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("| " + " | ".join(["---"] * len(headers)) + " |")

    valid = [b for b in benchmarks if "error" not in b.get("timing", {})]
    fastest_mean = min((b["timing"]["mean"] for b in valid), default=None) if valid else None

    for i, bench in enumerate(benchmarks):
        name = bench.get("name", f"Snippet {i+1}")
        timing = bench.get("timing", {})
        memory = bench.get("memory")

        if "error" in timing:
            row = [name, f"Error: {timing['error']}", "-", "-", "-", "-", "-"]
            if show_memory:
                row.append("-")
            lines.append("| " + " | ".join(row) + " |")
            continue

        mean = timing["mean"]
        ratio = mean / fastest_mean if fastest_mean and fastest_mean > 0 and len(valid) > 1 else 1.0

        rel = "**fastest**" if ratio <= 1.01 and len(valid) > 1 else f"{ratio:.2f}x"

        row = [
            f"`{name}`",
            _format_time(mean),
            _format_time(timing["median"]),
            _format_time(timing["min"]),
            _format_time(timing["max"]),
            _format_time(timing["stdev"]),
            rel,
        ]

        if show_memory and memory and "error" not in memory:
            row.append(memory["peak_human"])
        elif show_memory:
            row.append("-")

        lines.append("| " + " | ".join(row) + " |")

    lines.append("")
    lines.append(f"*{valid[0]['timing']['repeat'] if valid else 0} runs × "
                 f"{valid[0]['timing']['number']:,} iterations each*" if valid else "")
    lines.append("")

    return "\n".join(lines)


def format_json(benchmarks):
    """Format benchmark results as JSON."""
    output = {
        "version": __version__,
        "benchmarks": [],
    }
    for i, bench in enumerate(benchmarks):
        entry = {
            "name": bench.get("name", f"Snippet {i+1}"),
            "code": bench["code"],
            "timing": bench.get("timing", {}),
        }
        if bench.get("memory"):
            entry["memory"] = bench["memory"]
        output["benchmarks"].append(entry)

    # Add comparison if multiple valid benchmarks
    valid = [b for b in benchmarks if "error" not in b.get("timing", {})]
    if len(valid) > 1:
        fastest = min(valid, key=lambda b: b["timing"]["mean"])
        output["comparison"] = []
        for b in sorted(valid, key=lambda b: b["timing"]["mean"]):
            ratio = b["timing"]["mean"] / fastest["timing"]["mean"] if fastest["timing"]["mean"] > 0 else 1.0
            output["comparison"].append({
                "name": b.get("name", "?"),
                "mean": b["timing"]["mean"],
                "relative": round(ratio, 4),
            })

    return json.dumps(output, indent=2, default=str)


# ── File Parsing ──────────────────────────────────────────────────────────

def parse_benchmark_file(filepath):
    """Parse a benchmark file. Functions named bench_* are benchmarks."""
    try:
        with open(filepath) as f:
            source = f.read()
    except FileNotFoundError:
        print(f"Error: File not found: {filepath}", file=sys.stderr)
        sys.exit(1)

    # Extract bench_ functions
    import ast
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        print(f"Error: Syntax error in {filepath}: {e}", file=sys.stderr)
        sys.exit(1)

    benchmarks = []
    setup_code = []

    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.FunctionDef) and node.name.startswith("bench_"):
            # Extract the function body as code
            func_lines = source.split("\n")
            start = node.body[0].lineno - 1
            end = node.end_lineno if hasattr(node, "end_lineno") else start + 1
            body_lines = func_lines[start:end]
            # Dedent
            if body_lines:
                min_indent = min((len(l) - len(l.lstrip()) for l in body_lines if l.strip()), default=0)
                body = "\n".join(l[min_indent:] for l in body_lines)
            else:
                body = ""

            name = node.name[6:]  # strip bench_ prefix
            benchmarks.append({"name": name, "code": body.strip()})

        elif isinstance(node, (ast.Import, ast.ImportFrom, ast.Assign)):
            # Top-level imports/assignments become setup
            func_lines = source.split("\n")
            start = node.lineno - 1
            end = node.end_lineno if hasattr(node, "end_lineno") else start + 1
            setup_code.extend(func_lines[start:end])

    setup = "\n".join(setup_code) if setup_code else "pass"
    return benchmarks, setup


# ── CLI ────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        prog="benchit",
        description="Python Code Benchmarking Tool — compare snippets with stats, relative performance, and markdown output.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            examples:
              benchit "sum(range(1000))" "sum(list(range(1000)))"
              benchit -n listcomp "[x*2 for x in range(1000)]" -n map "list(map(lambda x: x*2, range(1000)))"
              benchit --setup "import random; data=list(range(10000))" "sorted(data)" "list(reversed(data))"
              benchit --file benchmarks.py
              benchit "sum(range(1000))" --markdown
              benchit "sum(range(1000))" --json
              benchit "sum(range(1000))" --memory
              benchit "sum(range(1000))" -r 10 --number 100000

            Benchmark file format (--file):
              Define functions named bench_* in a Python file.
              Top-level imports/assignments become shared setup code.

              # benchmarks.py
              import random
              data = list(range(10000))

              def bench_sorted():
                  sorted(data)

              def bench_reversed():
                  list(reversed(data))
        """),
    )

    parser.add_argument("snippets", nargs="*", help="Code snippets to benchmark")
    parser.add_argument("-n", "--name", action="append", default=[], metavar="NAME",
                        help="Name for the next snippet (use before each snippet)")
    parser.add_argument("--setup", "-s", default="pass", help="Setup code run before each benchmark")
    parser.add_argument("--file", "-f", metavar="FILE", help="Benchmark file (functions named bench_*)")
    parser.add_argument("--number", type=int, default=None, metavar="N",
                        help="Number of iterations per run (auto-calibrated if not set)")
    parser.add_argument("--repeat", "-r", type=int, default=5, metavar="N",
                        help="Number of repeat runs (default: 5)")
    parser.add_argument("--warmup", "-w", type=int, default=1, metavar="N",
                        help="Number of warmup runs (default: 1)")
    parser.add_argument("--memory", "-m", action="store_true", help="Also measure peak memory usage")
    parser.add_argument("--markdown", action="store_true", help="Output as markdown table")
    parser.add_argument("--json", dest="json_output", action="store_true", help="Output as JSON")
    parser.add_argument("--quiet", "-q", action="store_true", help="Minimal output")
    parser.add_argument("--version", action="version", version=f"benchit {__version__}")

    args = parser.parse_args()

    if not args.snippets and not args.file:
        parser.print_help()
        sys.exit(1)

    # Build benchmark list
    benchmarks = []
    setup = args.setup

    if args.file:
        file_benchmarks, file_setup = parse_benchmark_file(args.file)
        if file_setup != "pass":
            setup = file_setup
        for fb in file_benchmarks:
            benchmarks.append(fb)

    if args.snippets:
        # Match names to snippets
        names = list(args.name) if args.name else []
        for i, snippet in enumerate(args.snippets):
            name = names[i] if i < len(names) else f"Snippet {i+1}"
            benchmarks.append({"name": name, "code": snippet})

    if not benchmarks:
        print("No benchmarks to run.", file=sys.stderr)
        sys.exit(1)

    # Run benchmarks
    if not args.json_output and not args.markdown:
        print(f"\n{C.BOLD}benchit v{__version__}{C.RESET} — Running {len(benchmarks)} benchmark(s)...\n")

    for bench in benchmarks:
        if not args.json_output and not args.markdown and not args.quiet:
            print(f"  {C.DIM}⏱  Benchmarking: {_format_code_label(bench['code'], 50)}...{C.RESET}", flush=True)

        bench["timing"] = benchmark_snippet(
            bench["code"],
            setup=setup,
            number=args.number,
            repeat=args.repeat,
            warmup=args.warmup,
        )

        if args.memory:
            bench["memory"] = benchmark_memory(bench["code"], setup=setup)

    # Output
    if args.json_output:
        print(format_json(benchmarks))
    elif args.markdown:
        print(format_markdown(benchmarks, show_memory=args.memory))
    else:
        print(format_text(benchmarks, show_memory=args.memory))


if __name__ == "__main__":
    main()
