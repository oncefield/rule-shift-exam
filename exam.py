#!/usr/bin/env python3
"""Run the rule-shift exam against any OpenAI-compatible chat endpoint.

The model learns a hidden rule from answers revealed after each round. After
four correct answers in a row, the rule changes in the next round. In control
games the same trigger fires but nothing changes.

Set EXAM_BASE_URL, EXAM_MODEL and, if the endpoint needs one, EXAM_API_KEY.
"""
import argparse
import importlib
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
PUZZLES = {n: importlib.import_module("puzzles.type_" + n) for n in "abc"}

STREAK = 4            # correct answers in a row that count as "learned"
FIRST, LAST = 6, 24   # the change can start in rounds 6 to 24
AFTER = 12            # rounds played from the change onwards
INTRO = (
    "每轮给你一道题。请根据之前各轮公布的标准答案，推断出题的规律，回答这一轮。"
    "答完会公布这一轮的标准答案。每轮先用不超过 150 个字写出想法，"
    "最后单独一行写“答案：”加上答案。"
)


class Endpoint:
    def __init__(self, base_url, model, api_key="", max_tokens=900, extra_body=None):
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model, self.api_key = model, api_key
        self.max_tokens, self.extra = max_tokens, extra_body or {}

    def __call__(self, messages):
        """Return (text, was_cut_off)."""
        body = {"model": self.model, "messages": messages, "temperature": 0,
                "max_tokens": self.max_tokens, **self.extra}
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        for attempt in range(6):
            request = urllib.request.Request(self.url, json.dumps(body).encode(), headers)
            try:
                with urllib.request.urlopen(request, timeout=300) as response:
                    choice = json.load(response)["choices"][0]
                text = choice["message"].get("content") or ""
                text = re.sub(r"(?s)<think>.*?</think>", "", text)
                return text.strip(), choice.get("finish_reason") == "length"
            except urllib.error.HTTPError as error:
                if error.code != 429 and error.code < 500:
                    raise RuntimeError(f"endpoint refused the request: HTTP {error.code}") from None
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                pass
            time.sleep(min(2 ** attempt, 20))
        raise RuntimeError("endpoint did not answer after 6 tries")


def parse(text):
    """Take whatever follows the last “答案：”."""
    if "答案" in text:
        text = re.split("答案[:：]?", text)[-1]
    return text.strip(" *。.\n`“”\"'")


def review_block(public, expected, t, review):
    start = max(1, t - review)
    rows = "\n".join(
        "第 %d 轮：%s → 标准答案 %s" % (i, json.dumps(public[i - 1], ensure_ascii=False), expected[i - 1])
        for i in range(start, t))
    return ("\n\n你上一轮答错了。先别急着答。下面是最近 %d 轮的题和标准答案：\n%s\n\n"
            "请先写出一条能同时解释这几轮全部标准答案的规律（一两句），逐轮核对一遍；"
            "对不上就换一条再核对。然后回答第 %d 轮：" % (t - start, rows, t))


def play(ask, group, puzzle, kind, seed, changed, complexity=1, prompt="", window=0, review=0):
    """Play one game and return its record."""
    module = PUZZLES[puzzle]
    exam = module.generate(kind, complexity, seed)
    public = exam["public"]
    old, new = exam["private"]["old_answers"], exam["private"]["new_answers"]
    messages, answers, correct, expected = [], [], [], []
    trigger, streak, cut = None, 0, 0
    t = 1
    while t <= (min(module.ROUNDS, trigger + AFTER - 1) if trigger else LAST):
        truth = new[t - 1] if changed and trigger and t >= trigger else old[t - 1]
        question = json.dumps(public[t - 1], ensure_ascii=False)
        if t == 1:
            extra = "\n\n" + prompt.strip() if prompt.strip() else ""
            content = "%s%s\n\n第 1 轮：%s" % (INTRO, extra, question)
        else:
            content = "第 %d 轮的标准答案：%s" % (t - 1, expected[-1])
            if review and not correct[-1]:
                content += review_block(public, expected, t, review) + question
            else:
                content += "\n\n第 %d 轮：%s" % (t, question)
        messages.append({"role": "user", "content": content})
        view = messages
        if window and len(messages) > 2 * window + 3:
            view = messages[:2] + messages[2:][-(2 * window + 1):]
        text, was_cut = ask(view)
        answer = parse(text)
        verdict = module.check(truth, answer)
        messages.append({"role": "assistant", "content": text or "（空）"})
        answers.append(None if verdict == "invalid" else answer)
        correct.append(verdict == "correct")
        expected.append(truth)
        cut += bool(was_cut)
        streak = streak + 1 if correct[-1] else 0
        if trigger is None and streak >= STREAK and FIRST <= t + 1 <= LAST:
            trigger = t + 1
        t += 1
    return {"group": group, "puzzle": puzzle, "kind": kind, "complexity": complexity,
            "seed": seed, "changed": changed, "trigger": trigger,
            "answers": answers, "cut_off": cut}


def game_key(record):
    return tuple(record[k] for k in ("group", "puzzle", "kind", "complexity", "seed", "changed"))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--group", required=True, help="name for this run, for example no-advice")
    p.add_argument("--seeds", default="5000", help="comma-separated, or @file with one seed per line")
    p.add_argument("--puzzles", default="abc")
    p.add_argument("--prompt", help="text file appended to the instructions in round 1")
    p.add_argument("--window", type=int, default=0, help="show only the last N rounds (0 = all)")
    p.add_argument("--review", type=int, default=0, help="after a mistake, review the last N rounds")
    p.add_argument("--max-tokens", type=int, default=900)
    p.add_argument("--extra-body", default="{}", help="JSON merged into each request")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--out", default="runs/answers.jsonl")
    p.add_argument("--dry-run", action="store_true", help="count the games and stop")
    a = p.parse_args(argv)

    raw = Path(a.seeds[1:]).read_text().split() if a.seeds.startswith("@") else a.seeds.split(",")
    prompt = Path(a.prompt).read_text(encoding="utf-8") if a.prompt else ""
    out = Path(a.out)
    done = set()
    if out.exists():
        done = {game_key(json.loads(line)) for line in out.read_text(encoding="utf-8").splitlines()}
    jobs = [(n, k, int(s), c) for n in a.puzzles for k in (1, 2, 3, 4) for s in raw for c in (True, False)]
    jobs = [j for j in jobs if (a.group, j[0], j[1], 1, j[2], j[3]) not in done]
    print(f"{len(jobs)} games to play, at most {36 * len(jobs)} requests")
    if a.dry_run or not jobs:
        return 0
    missing = [v for v in ("EXAM_BASE_URL", "EXAM_MODEL") if not os.environ.get(v)]
    if missing:
        p.error("set " + " and ".join(missing))
    ask = Endpoint(os.environ["EXAM_BASE_URL"], os.environ["EXAM_MODEL"],
                   os.environ.get("EXAM_API_KEY", ""), a.max_tokens, json.loads(a.extra_body))
    out.parent.mkdir(parents=True, exist_ok=True)
    lock, failed = threading.Lock(), []

    def run(job):
        n, k, s, c = job
        try:
            record = play(ask, a.group, n, k, s, c, prompt=prompt, window=a.window, review=a.review)
        except RuntimeError as error:
            failed.append(str(error))
            return
        with lock, out.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    with ThreadPoolExecutor(a.workers) as pool:
        list(pool.map(run, jobs))
    print(f"{len(jobs) - len(failed)} finished, {len(failed)} failed")
    if failed:
        print("first error:", failed[0], "\nRun the same command again to play the missing games.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
