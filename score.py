#!/usr/bin/env python3
"""Score recorded games. Offline, standard library only.

  python3 score.py                                    table for every group
  python3 score.py --compare rule-change general      paired difference
"""
import argparse
import json
import random
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from exam import PUZZLES, ROOT


@lru_cache(maxsize=None)
def exam_for(puzzle, kind, complexity, seed):
    return PUZZLES[puzzle].generate(kind, complexity, seed)


def grade(r):
    """Work out everything the tables need from one recorded game."""
    module = PUZZLES[r["puzzle"]]
    exam = exam_for(r["puzzle"], r["kind"], r["complexity"], r["seed"])
    old, new = exam["private"]["old_answers"], exam["private"]["new_answers"]
    trigger = r["trigger"]
    truth = module.answers_for(exam, trigger if r["changed"] and trigger else None)
    info = module.analyze(exam["public"], truth)
    solvable, n = info["solvable"], len(r["answers"])
    ok = [module.check(truth[i], a) == "correct" if a is not None else False
          for i, a in enumerate(r["answers"])]
    g = {"scored": [ok[i] for i in range(n) if solvable[i]], "learned": trigger is not None,
         "steady": [], "after": [], "stale": [], "switched": None}
    if trigger is None:
        return g
    if not r["changed"]:
        g["steady"] = [ok[t - 1] for t in range(trigger, n + 1) if solvable[t - 1]]
        return g
    refuted = info["refuted_round"]
    use = [t for t in range(refuted + 1, n + 1) if solvable[t - 1] and old[t - 1] != new[t - 1]]
    g["after"] = [ok[t - 1] for t in use]
    g["stale"] = [str(r["answers"][t - 1]) == str(old[t - 1]) for t in use]
    g["switched"] = any(all(ok[t - 1:t + 2]) for t in range(refuted + 1, n - 1))
    return g


def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def share(games, field):
    flat = [v for g in games for v in g[field]]
    return sum(flat) / len(flat) if flat else float("nan")


def summary(records):
    groups = defaultdict(list)
    for r in records:
        groups[r["group"]].append((r, grade(r)))
    table = {}
    for name, rows in groups.items():
        games = [g for _, g in rows]
        switched = [g["switched"] for g in games if g["switched"] is not None]
        table[name] = {"games": len(games), "score": 10 * share(games, "scored"),
                       "learned": sum(g["learned"] for g in games), "steady": share(games, "steady"),
                       "after": share(games, "after"), "stale": share(games, "stale"),
                       "switched": (sum(switched), len(switched)),
                       "cut_off": sum(r["cut_off"] for r, _ in rows)}
    return table


def compare(records, a, b, draws=4000, seed=7):
    """Mean paired difference in score, a minus b, with a bootstrap interval over games."""
    scores = {a: {}, b: {}}
    for r in records:
        if r["group"] in scores:
            key = (r["puzzle"], r["kind"], r["complexity"], r["seed"], r["changed"])
            s = grade(r)["scored"]
            scores[r["group"]][key] = 10 * sum(s) / len(s)
    keys = sorted(scores[a].keys() & scores[b].keys())
    if not keys:
        raise ValueError(f"{a} and {b} share no games")
    diff = [scores[a][k] - scores[b][k] for k in keys]
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(diff, k=len(diff))) / len(diff) for _ in range(draws))
    return len(diff), sum(diff) / len(diff), means[int(draws * .025)], means[int(draws * .975) - 1]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file", nargs="?", default=str(ROOT / "data" / "answers.jsonl"))
    p.add_argument("--compare", nargs=2, metavar=("A", "B"))
    a = p.parse_args(argv)
    records = load(a.file)
    if a.compare:
        n, mean, low, high = compare(records, *a.compare)
        print(f"{a.compare[0]} minus {a.compare[1]}: {mean:+.2f} over {n} paired games, "
              f"95% interval {low:+.2f} to {high:+.2f}")
        return 0
    print("| Group | Games | Score | Learned | Correct, unchanged | Correct, after change "
          "| Old answer | Switched | Cut off |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for name, s in sorted(summary(records).items()):
        print(f"| {name} | {s['games']} | {s['score']:.1f} | {s['learned']} | {s['steady']:.0%} | "
              f"{s['after']:.0%} | {s['stale']:.0%} | {s['switched'][0]}/{s['switched'][1]} | {s['cut_off']} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
