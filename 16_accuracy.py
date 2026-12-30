"""Stage 7: run the whole workflow on a labelled set and measure it.

05_eval.py measured one node. This file measures the final answer of the
graph in 15_skills.py on the cases in eval/cases.json. The folder eval/ also
has its own made-up log, competitor results and catalog.

The cases are split in two:

    dev    used to find mistakes and fix them
    test   only for measuring; never change the workflow because of these

A score on cases you have tuned for is too good to be true. The test score
is the honest one.

    python 16_accuracy.py         run everything
    python 16_accuracy.py dev     run only the dev cases
"""
import json
import sys
import time
from collections import Counter
from importlib import import_module
from math import sqrt
from pathlib import Path

flow = import_module("15_skills")
sources = import_module("08_sources")

EVAL_DIR = Path(__file__).parent / "eval"


def outcome(state: dict) -> str:
    """The one word we compare: the cause, or the status if there is none."""
    return state["cause"] if state["status"] == "attributed" else state["status"]


def likely_range(correct: int, total: int) -> tuple[float, float]:
    """The 95% confidence interval of an accuracy (Wilson's formula).

    With few cases, luck matters a lot. This is the range in which the true
    accuracy plausibly lies.
    """
    z = 1.96
    p = correct / total
    middle = p + z * z / (2 * total)
    spread = z * sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    scale = 1 + z * z / total
    return (middle - spread) / scale, (middle + spread) / scale


def run_cases(cases: list[dict]) -> list[dict]:
    """Run the graph on every case, 8 at a time."""
    inputs = [{"feedback": case["feedback"]} for case in cases]
    # return_exceptions: one crash must not throw away all other results.
    states = flow.graph.batch(inputs, {"max_concurrency": 8}, return_exceptions=True)
    results = []
    for case, state in zip(cases, states):
        crashed = isinstance(state, Exception)
        got = f"crashed: {state!r}" if crashed else outcome(state)
        results.append({**case, "got": got, "state": {} if crashed else state})
    return results


def print_report(name: str, results: list[dict]) -> None:
    total = len(results)
    correct = sum(r["got"] == r["expected"] for r in results)
    low, high = likely_range(correct, total)
    print(f"=== {name}: {correct}/{total} correct = {correct / total:.0%} "
          f"(likely between {low:.0%} and {high:.0%})")

    # Accuracy alone can be fooled: sending every case to a human is never
    # wrong, and useless. So also look at the cases answered automatically.
    answered = [r for r in results if r["state"].get("status") == "attributed"]
    right = sum(r["got"] == r["expected"] for r in answered)
    print(f"    answered without a human: {len(answered)}/{total}, of which correct: {right}")
    retried = sum(len(r["state"].get("tries", [])) > 1 for r in results)
    print(f"    needed more than one try: {retried}")

    print("    per expected answer:")
    totals = Counter(r["expected"] for r in results)
    for expected, count in totals.items():
        right = sum(r["got"] == expected for r in results if r["expected"] == expected)
        print(f"      {expected}: {right}/{count}")

    for r in results:
        if r["got"] != r["expected"]:
            print(f"    WRONG: {r['feedback']}")
            print(f"      expected {r['expected']}, got {r['got']}")
            for one in r["state"].get("tries", []):
                print(f"      try: {one['cause']}: {one['explanation']}")
                for problem in one["problems"]:
                    print(f"        problem: {problem}")
    print()


if __name__ == "__main__":
    splits = sys.argv[1:] or ["dev", "test"]
    sources.SANDBOX = EVAL_DIR          # read the evaluation data instead
    cases = json.loads((EVAL_DIR / "cases.json").read_text(encoding="utf-8"))
    cases = [case for case in cases if case["split"] in splits]

    start = time.time()
    results = run_cases(cases)
    print(f"{len(cases)} cases in {time.time() - start:.0f} seconds\n")
    for split in splits:
        print_report(split, [r for r in results if r["split"] == split])
