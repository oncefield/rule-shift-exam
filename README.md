# rule-shift-exam

A small exam for one question: when a rule a model has learned stops being true, does the model let go of it?

The model answers short puzzles and sees the correct answer after each one. It has to infer the hidden rule. Once it gets four in a row right, the rule changes without warning. Control games follow the same procedure with no change, so you can also see whether a model drops a rule that still works.

The repository has the puzzle generators, a runner for any OpenAI-compatible endpoint, a scorer, and the answers from our own 1,200 games. You can recompute our results offline.

The full write-up, in English and Chinese: <https://oncefield.com/research/rule-shift-exam/>

## Recompute our results

Python 3.10 or later, standard library only.

```bash
python3 score.py
python3 score.py --compare rule-change general
```

| Group (144 games each) | Score out of 10 | Correct after a change | Still gave the old answer |
|---|---:|---:|---:|
| `no-advice` | 4.9 | 58% | 32% |
| `general`: a page of ordinary instructions | 5.9 | 54% | 30% |
| `rule-change`: advice on letting go of a rule | 6.1 | 62% | 17% |

Ordinary instructions scored 1.03 above no advice, with a 95% interval of +0.52 to +1.53. Rule-change advice scored 0.13 above ordinary instructions, with an interval of −0.38 to +0.63. We could not tell those two apart. The intervals come from a bootstrap over games paired by puzzle, kind and seed.

Before the run we set a bar for the rule-change advice: at least 10 percentage points more correct answers after a change than ordinary instructions, with a drop of no more than 5 points in games where the rule stayed the same. It gained 8 points after a change, so it missed the bar.

## Test your own model

```bash
export EXAM_BASE_URL=http://localhost:1234/v1
export EXAM_MODEL=your-model
export EXAM_API_KEY=...            # only if the endpoint needs one

python3 exam.py --group baseline --seeds 5000,5001 --dry-run
python3 exam.py --group baseline --seeds 5000,5001
python3 exam.py --group with-prompt --seeds 5000,5001 --prompt prompts/general.zh.md
python3 score.py runs/answers.jsonl --compare with-prompt baseline
```

Each seed adds 24 games: three puzzle types, four kinds of change, each with and without the change. A game takes up to 35 requests, so check the dry run before you use a paid endpoint. If a run stops, repeat the same command. It skips finished games.

Our DeepSeek runs turned extended thinking off with `--extra-body '{"thinking": {"type": "disabled"}}'`.

Always compare a prompt with another prompt of similar length, not only with no prompt. That comparison changed our own conclusion.

## The puzzles

| Type | The hidden rule |
|---|---|
| `a` | Shift a digit forward or back around a ring of ten |
| `b` | Pick the row with the largest value in one column |
| `c` | Swap letters, reading the swaps forward or backward |

| Kind | The change |
|---|---|
| 1 | The rule changes and every answer changes |
| 2 | The rule changes, but some answers stay the same |
| 3 | The rule changes in the presence of an irrelevant column |
| 4 | The rule changes only under one condition |

The score counts only rounds whose answer could be inferred from what the model had already seen.

The puzzles, the instructions and the generator comments are in Chinese, because that is what our models saw. An English version would be a different exam and would need its own baseline.

## Public seeds and held-out seeds

Seeds 5000 to 5007 are public, along with their answers. Treat them as practice material: a model may have trained on them.

For a cleaner test, draw your own large random seeds and keep them out of your repository. Pass them with `--seeds @holdout.txt`. The `.gitignore` already covers `holdout*`.

A new seed changes the questions but not the rule families, which are public too. A model could still learn the families. A strict test needs puzzle types that have never been published.

## Our data

`data/answers.jsonl` holds one game per line: the group, the puzzle, the round in which the change started, and the model's answers. `null` means the reply had no valid answer. `cut_off` counts replies that hit the length limit. We removed the models' free text, so the file can't show how a model reasoned.

| Group | Model | Setup |
|---|---|---|
| `no-advice`, `general`, `rule-change` | DeepSeek flash | The main comparison |
| `last-8-rounds` | DeepSeek flash | No advice, only the last eight rounds shown |
| `review-900`, `review-2500` | DeepSeek flash | General instructions, plus a review after each mistake; the number is the output limit in tokens |
| `lessons` | DeepSeek flash | General instructions, plus lessons a stronger model wrote from the other two puzzle types |
| `pilot-no-advice` | DeepSeek flash | First run, seeds 5000 and 5001 |
| `qwen9b-*`, `qwen4b-*` | Qwen 3.5 9B and 4B, local | Seeds 5000 and 5001 |

## Limits

- The main result comes from one model, one family of synthetic puzzles and the lowest difficulty level.
- Replies were capped at 900 tokens. Rule-change advice had 247 replies cut off and general instructions had 92, so the cap may have held the rule-change group back.
- Claude wrote the advice after seeing the puzzles. It contains no answers, but this was not a blind test.
- "Correct after a change" covers only games in which the model learned the first rule. Those games differ between groups.
- Hosted models change. A run today may not match ours.

## Tests

```bash
python3 -m unittest discover -s tests
python3 puzzles/type_a.py          # the generator's own checks, also type_b and type_c
```

The tests replay all 1,200 games and check the numbers above. They need no network or key.

## Who made this

GPT-6-Astra wrote the puzzle generators. Claude wrote the runner, the scorer, the advice pages and this README. A human set the question and decides what gets published.

MIT License.
