import contextlib
import io
import json
import os
import re
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import exam
import score

RECORDS = score.load(ROOT / "data" / "answers.jsonl")


class Generators(unittest.TestCase):
    def test_same_seed_gives_the_same_exam(self):
        for module in exam.PUZZLES.values():
            for kind in (1, 2, 3, 4):
                self.assertEqual(module.generate(kind, 1, 5000), module.generate(kind, 1, 5000))
                self.assertNotEqual(module.generate(kind, 1, 5000), module.generate(kind, 1, 5001))

    def test_question_never_carries_the_answer_key(self):
        for module in exam.PUZZLES.values():
            for question in module.generate(4, 1, 5000)["public"]:
                self.assertFalse({"rule", "old_answers", "new_answers", "seed"} & set(question))


class Replay(unittest.TestCase):
    def test_every_published_game_replays_to_the_same_trigger(self):
        for r in RECORDS:
            answers = iter(r["answers"])

            def ask(messages):
                a = next(answers)
                return ("答案：看不出" if a is None else "想法\n答案：%s" % a), False

            again = exam.play(ask, r["group"], r["puzzle"], r["kind"], r["seed"], r["changed"], r["complexity"])
            for field in ("trigger", "answers"):
                self.assertEqual(again[field], r[field], exam.game_key(r))
            self.assertIsNone(next(answers, None))


class PublishedNumbers(unittest.TestCase):
    def test_main_table(self):
        s = score.summary(RECORDS)
        want = {"no-advice": (4.9, 89, 93, 58, 32, (27, 42), 85),
                "general": (5.9, 112, 93, 54, 30, (31, 56), 92),
                "rule-change": (6.1, 112, 95, 62, 17, (41, 58), 247)}
        for name, (points, learned, steady, after, stale, switched, cut) in want.items():
            g = s[name]
            self.assertEqual((round(g["score"], 1), g["learned"], round(100 * g["steady"]), round(100 * g["after"]),
                              round(100 * g["stale"]), g["switched"], g["cut_off"]),
                             (points, learned, steady, after, stale, switched, cut), name)

    def test_paired_differences(self):
        for a, b, want in (("general", "no-advice", 1.03), ("rule-change", "no-advice", 1.16),
                           ("rule-change", "general", 0.13)):
            n, mean, low, high = score.compare(RECORDS, a, b)
            self.assertEqual((n, round(mean, 2)), (144, want))
            self.assertTrue(low < mean < high)


class Runner(unittest.TestCase):
    def test_parse_takes_the_last_answer(self):
        self.assertEqual(exam.parse("答案：3\n再想想\n**答案：7**"), "7")

    def test_window_and_review_shape_what_the_model_sees(self):
        views = []

        def ask(messages):
            views.append(list(messages))
            return "答案：看不出", False

        exam.play(ask, "x", "a", 1, 5000, True, window=8, review=6)
        self.assertEqual(max(map(len, views)), 19)
        self.assertIn("最近 6 轮", views[-1][-1]["content"])

    def test_full_run_against_a_local_endpoint_and_resume(self):
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                seen.append((self.path, self.headers.get("Authorization"), body))
                reply = json.dumps({"choices": [{"message": {"content": "答案：A"}, "finish_reason": "length"}]})
                self.send_response(200)
                self.end_headers()
                self.wfile.write(reply.encode())

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        env = {"EXAM_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1", "EXAM_MODEL": "m",
               "EXAM_API_KEY": "test-value", "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, env):
            out = Path(d) / "a.jsonl"
            args = ["--group", "g", "--puzzles", "b", "--seeds", "7", "--out", str(out), "--extra-body", '{"top_k": 1}']
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(exam.main(args), 0)
                calls = len(seen)
                self.assertEqual(exam.main(args), 0)
            self.assertEqual(len(seen), calls, "a finished run must not call the model again")
            records = score.load(out)
            self.assertNotIn("test-value", out.read_text(encoding="utf-8"))
        self.assertEqual(len(records), 8)
        self.assertEqual(records[0]["cut_off"], len(records[0]["answers"]))
        path, auth, body = seen[0]
        self.assertEqual((path, auth, body["top_k"]), ("/v1/chat/completions", "Bearer test-value", 1))


class Clean(unittest.TestCase):
    def test_no_keys_or_private_paths(self):
        bad = re.compile(r"sk-[A-Za-z0-9]{8,}|/Users/|/Volumes/|192\.168\.|\.env['\"]")
        for path in ROOT.rglob("*"):
            if path.suffix in (".py", ".md", ".jsonl") and path != Path(__file__).resolve() and "runs" not in path.parts:
                self.assertIsNone(bad.search(path.read_text(encoding="utf-8")), path)


if __name__ == "__main__":
    unittest.main()
