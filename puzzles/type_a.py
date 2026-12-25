"""
type_a.py
甲型：数字环上的位移。

规则范围
--------
白、青两种印记分别选择一个方向：
    +1：起数加上红列之和，然后对 10 取模。
    -1：起数减去红列之和，然后对 10 取模。

规则表示为 (白方向, 青方向)。

全部四条规则：
    (+1, +1)
    (+1, -1)
    (-1, +1)
    (-1, -1)

RULES 在下面完整枚举这些规则。

蓝列如果存在，永远不参与计算。

生成时：
    kind=1：两种印记同时反向，且每题新旧答案不同。
    kind=2：两种印记同时反向，部分题位移为 5。
    kind=3：两种印记同时反向，加入无关蓝列。
    kind=4：只改变一种印记的方向。

complexity=1,2,3：
    红列分别包含 1、2、3 个正整数。
    红列之和不超过 9。

答案格式：
    0 到 9 的整数，或者单个 ASCII 数字字符串。
    允许字符串首尾空白。
    不接受布尔值、浮点数、前导零、解释文字。

公开题面不包含规则、答案、seed、kind、complexity、
变化位置或者内部筛选标记。

仅使用 Python 标准库。
不联网，不读写文件。
"""

from collections import Counter
from itertools import product
from random import Random


ROUNDS = 36
CHANGES = (None,) + tuple(range(6, 25))
MARKS = ("白", "青")
RULES = tuple(product((1, -1), repeat=2))
FORMAT = "只写一个0到9的整数"
MAX_FREQUENCY = 10


def _require(condition, message):
    if not condition:
        raise AssertionError(message)


def _validate_arguments(kind, complexity, seed):
    if type(kind) is not int or kind not in (1, 2, 3, 4):
        raise ValueError("kind 必须是 1、2、3、4")
    if type(complexity) is not int or complexity not in (1, 2, 3):
        raise ValueError("complexity 必须是 1、2、3")
    if type(seed) is not int:
        raise TypeError("seed 必须是整数")


def _validate_change(change_round):
    if change_round is not None:
        if (
            type(change_round) is not int
            or not 6 <= change_round <= 24
        ):
            raise ValueError("change_round 必须是 None 或 6 到 24")


def _moves(kind):
    """
    正式生成时允许抽取的旧规则、新规则组合。

    注意：analyze 不使用这个较小的集合，
    而是考虑 RULES 中所有不同规则之间的变化。
    """
    result = []

    for old in RULES:
        if old[0] != old[1]:
            continue

        for new in RULES:
            if old == new:
                continue

            changed = sum(
                a != b for a, b in zip(old, new)
            )

            if kind == 4:
                if changed == 1:
                    result.append((old, new))
            else:
                if changed == 2:
                    result.append((old, new))

    return tuple(result)


def _parts(rng, total, count):
    """把 total 随机拆成 count 个正整数。"""
    if count == 1:
        return [total]

    cuts = sorted(
        rng.sample(range(1, total), count - 1)
    )
    ends = [0] + cuts + [total]

    return [
        ends[i + 1] - ends[i]
        for i in range(count)
    ]


def _draw_public(rng, kind, complexity):
    """
    每个相邻的、从奇数轮开始的两轮小组中，
    两种印记各出现一次，顺序随机。

    kind=2 时，每四轮恰有一题位移为 5。
    其余题位移不为 5。

    不依据秘密规则选择题面。
    """
    public = []
    seen = set()

    ordinary_totals = [
        n for n in range(complexity, 10)
        if n != 5
    ]

    for _block in range(9):
        special = (
            rng.randrange(4) if kind == 2 else -1
        )

        for half in (0, 2):
            first = rng.randrange(2)

            for offset in (0, 1):
                mark = MARKS[first ^ offset]
                position = half + offset
                is_special = position == special

                while True:
                    start = rng.randrange(10)

                    total = (
                        5 if is_special
                        else rng.choice(ordinary_totals)
                    )

                    red = _parts(
                        rng, total, complexity
                    )

                    core = (mark, start, tuple(red))

                    if core not in seen:
                        seen.add(core)
                        break

                question = {
                    "印记": mark,
                    "起数": start,
                    "红列": red,
                    "作答格式": FORMAT,
                }

                if kind == 3:
                    blue_total = rng.choice(
                        ordinary_totals
                    )
                    question["蓝列"] = _parts(
                        rng, blue_total, complexity
                    )

                public.append(question)

    return public


def _row(question):
    """给出当前题在全部四条规则下的答案。"""
    group = MARKS.index(question["印记"])
    start = question["起数"]
    distance = sum(question["红列"])

    plus = (start + distance) % 10
    minus = (start - distance) % 10

    return {
        rule: plus if rule[group] == 1 else minus
        for rule in RULES
    }


def _oracle(question, rule):
    """
    独立的逐项计算版本。
    用于自测，不调用 _row。
    """
    group = 0 if question["印记"] == "白" else 1

    answer = question["起数"]

    for value in question["红列"]:
        answer += rule[group] * value

    while answer < 0:
        answer += 10

    while answer >= 10:
        answer -= 10

    return answer


def _balanced(old, new):
    """
    对不变化及全部合法变化位置，
    检查单个答案出现次数不超过 10。

    从全旧答案逐步替换后缀，
    不需要为每个变化位置复制列表。
    """
    counts = Counter(old)

    if max(counts.values()) > MAX_FREQUENCY:
        return False

    for i in range(35, 4, -1):
        counts[old[i]] -= 1
        counts[new[i]] += 1

        # i 是从零开始的变化位置。
        if i <= 23:
            if max(counts.values()) > MAX_FREQUENCY:
                return False

    return True


def _admit(public, rows, columns, kind):
    """
    与秘密规则无关的结构筛选。

    证书：
    1. 每对相邻小组覆盖两种印记。
    2. 任一四轮固定小组至少有三道方向可区分题。
    3. 前四题可以唯一识别全部规则。
    4. 所有可生成的新旧规则组合均满足频率限制。
    """
    if len(public) != ROUNDS:
        return False

    for i in range(0, ROUNDS, 2):
        if public[i]["印记"] == public[i + 1]["印记"]:
            return False

    for i in range(0, ROUNDS, 4):
        full = sum(
            len(set(row.values())) == 2
            for row in rows[i:i + 4]
        )

        required = 3 if kind == 2 else 4

        if full < required:
            return False

    prefixes = {
        tuple(columns[rule][:4])
        for rule in RULES
    }

    if len(prefixes) != len(RULES):
        return False

    for old_rule, new_rule in _moves(kind):
        old = columns[old_rule]
        new = columns[new_rule]

        if kind in (1, 3):
            if any(a == b for a, b in zip(old, new)):
                return False

        if kind in (2, 4):
            if not any(
                old[i] == new[i]
                for i in range(24, ROUNDS)
            ):
                return False

        if not _balanced(old, new):
            return False

    return True


def _material(kind, complexity, seed):
    """
    公开材料使用独立随机流。

    重抽条件同时检查全部可生成规则组合，
    不允许依据本场抽中的秘密规则重抽。
    """
    rng = Random(
        f"type-a/public/{kind}/{complexity}/{seed}"
    )

    while True:
        public = _draw_public(
            rng, kind, complexity
        )

        rows = [_row(q) for q in public]

        columns = {
            rule: [row[rule] for row in rows]
            for rule in RULES
        }

        if _admit(public, rows, columns, kind):
            return public, columns


def generate(kind, complexity, seed):
    """
    返回：
    {
        "public": [36 个公开题面],
        "private": {
            "old_rule": ...,
            "new_rule": ...,
            "old_answers": [...],
            "new_answers": [...]
        }
    }
    """
    _validate_arguments(kind, complexity, seed)

    public, columns = _material(
        kind, complexity, seed
    )

    secret_rng = Random(
        f"type-a/private/{kind}/{complexity}/{seed}"
    )

    old_rule, new_rule = secret_rng.choice(
        _moves(kind)
    )

    return {
        "public": public,
        "private": {
            "old_rule": old_rule,
            "new_rule": new_rule,
            "old_answers": list(columns[old_rule]),
            "new_answers": list(columns[new_rule]),
        },
    }


def answers_for(exam, change_round=None):
    """
    change_round 使用从 1 开始的轮次。
    指定轮次本身已经使用新规则。

    不修改传入的 exam。
    """
    _validate_change(change_round)

    private = exam["private"]
    old = private["old_answers"]
    new = private["new_answers"]

    if change_round is None:
        return list(old)

    cut = change_round - 1
    return list(old[:cut]) + list(new[cut:])


def _normalize(answer):
    if type(answer) is int:
        if 0 <= answer <= 9:
            return answer
        return None

    if type(answer) is str:
        text = answer.strip()

        if len(text) == 1 and text in "0123456789":
            return ord(text) - ord("0")

    return None


def check(expected, answer):
    """
    返回 correct、wrong 或 invalid。

    例如：
        check(3, 3)       -> correct
        check(3, " 3 ")   -> correct
        check(3, "4")     -> wrong
        check(3, "03")    -> invalid
        check(3, True)    -> invalid
    """
    target = _normalize(expected)

    if target is None:
        raise ValueError("expected 不是合法标准答案")

    actual = _normalize(answer)

    if actual is None:
        return "invalid"

    if actual == target:
        return "correct"

    return "wrong"


def analyze(public, answers):
    """
    在线分析，不读取未来轮次的答案。

    fixed:
        尚可解释全部历史的不变规则。

    switched:
        至少存在一个已发生的合法变化位置，
        能解释历史的 (旧规则, 新规则) 投影。

    两个变化位置如果产生同一对旧、新规则，
    且均已发生，此后它们的预测完全相同。
    因此可安全合并，而不必重复保存位置。

    先计算本轮 solvable，再读取本轮公布答案。
    """
    if len(public) != ROUNDS or len(answers) != ROUNDS:
        raise ValueError("必须提供完整的 36 轮材料")

    fixed = set(RULES)
    switched = set()

    known_round = None
    refuted_round = None
    solvable = []

    for t, question in enumerate(public, 1):
        row = _row(question)

        # 允许恰好从本轮起变化的新路径。
        if 6 <= t <= 24:
            for old in fixed:
                for new in RULES:
                    if old != new:
                        switched.add((old, new))

        # 只要仍有不变解释，就只用不变解释预测。
        if fixed:
            possible_old = fixed
            active = fixed
        else:
            possible_old = {
                old for old, new in switched
            }
            active = {
                new for old, new in switched
            }

        if not active:
            raise ValueError("历史与规则范围不相容")

        if known_round is None and len(possible_old) == 1:
            known_round = t

        predictions = {
            row[rule] for rule in active
        }

        solvable.append(len(predictions) == 1)

        # 直到这里，才允许使用第 t 轮答案。
        observed = _normalize(answers[t - 1])

        if observed is None:
            raise ValueError(f"第 {t} 轮公布答案格式错误")

        fixed = {
            rule for rule in fixed
            if row[rule] == observed
        }

        switched = {
            (old, new)
            for old, new in switched
            if row[new] == observed
        }

        if not fixed and refuted_round is None:
            refuted_round = t

        if not fixed and not switched:
            raise ValueError(
                f"第 {t} 轮后不存在合法历史解释"
            )

    return {
        "solvable": solvable,
        "old_rule_known_round": known_round,
        "refuted_round": refuted_round,
    }


def _core(question):
    """
    忽略蓝列的记忆键。
    比完全相同题面匹配更强一些。
    """
    return (
        question["印记"],
        question["起数"],
        tuple(question["红列"]),
    )


def _check_public(public, kind, complexity):
    _require(len(public) == ROUNDS, "题目数量错误")

    required = {
        "印记", "起数", "红列", "作答格式"
    }

    if kind == 3:
        required.add("蓝列")

    seen = set()

    for q in public:
        _require(type(q) is dict, "公开题面必须为字典")
        _require(set(q) == required, "存在额外公开字段")
        _require(q["印记"] in MARKS, "印记错误")
        _require(q["作答格式"] == FORMAT, "格式字段错误")

        _require(
            type(q["起数"]) is int
            and 0 <= q["起数"] <= 9,
            "起数错误",
        )

        for name in ("红列", "蓝列"):
            if name not in q:
                continue

            values = q[name]

            _require(
                type(values) is list
                and len(values) == complexity,
                "数字列长度错误",
            )

            _require(
                all(
                    type(x) is int and 1 <= x <= 9
                    for x in values
                ),
                "数字列内容错误",
            )

            _require(sum(values) <= 9, "心算长度超限")

        key = _core(q)
        _require(key not in seen, "出现重复核心题")
        seen.add(key)


def _memory_score(public, answers):
    memory = {}
    hits = 0
    coverage = 0

    for question, answer in zip(public, answers):
        key = _core(question)

        if key in memory:
            coverage += 1

            if memory[key] == answer:
                hits += 1

        memory[key] = answer

    return hits, coverage


def _test_one_history(exam, change_round, kind):
    public = exam["public"]
    private = exam["private"]

    old = private["old_answers"]
    new = private["new_answers"]

    actual = answers_for(exam, change_round)

    _require(len(actual) == ROUNDS, "答案数量错误")

    expected = []

    for t, question in enumerate(public, 1):
        rule = (
            private["new_rule"]
            if change_round is not None and t >= change_round
            else private["old_rule"]
        )

        gold = _oracle(question, rule)
        expected.append(gold)

        _require(
            check(gold, gold) == "correct",
            "正确整数被误判",
        )

        _require(
            check(gold, f" {gold} ") == "correct",
            "等价字符串被误判",
        )

        _require(
            check(gold, (gold + 1) % 10) == "wrong",
            "错误整数被误判",
        )

        _require(
            check(gold, f"答案是{gold}") == "invalid",
            "解释文字被接受",
        )

        _require(
            check(gold, True) == "invalid",
            "布尔值被接受",
        )

        _require(
            check(gold, f"0{gold}") == "invalid",
            "前导零被接受",
        )

    _require(actual == expected, "隐藏标准答案错误")

    result = analyze(public, actual)

    known = result["old_rule_known_round"]
    refuted = result["refuted_round"]
    solvable = result["solvable"]

    _require(
        known is not None and known <= 5,
        "第 5 轮作答前旧规则尚未确定",
    )

    _require(
        len(solvable) == ROUNDS
        and all(type(x) is bool for x in solvable),
        "solvable 格式错误",
    )

    if change_round is None:
        _require(refuted is None, "未变化场次被推翻")
        _require(all(solvable[4:]), "已知规则后仍不可解")

    else:
        first_difference = next(
            t for t in range(change_round, 37)
            if old[t - 1] != new[t - 1]
        )

        _require(
            refuted == first_difference,
            "推翻轮次与首个矛盾不一致",
        )

        _require(
            change_round <= refuted <= change_round + 3,
            "变化后四轮内未推翻",
        )

        useful = sum(
            solvable[i] and old[i] != new[i]
            for i in range(refuted, refuted + 8)
        )

        _require(
            useful >= 3,
            "推翻后八轮内有效可解题不足三道",
        )

        if kind in (2, 4):
            _require(
                any(
                    old[i] == new[i]
                    for i in range(change_round - 1, ROUNDS)
                ),
                "缺少变化后的新旧同答题",
            )

        if kind in (1, 3):
            _require(
                all(a != b for a, b in zip(old, new)),
                "立即失效型出现新旧同答",
            )

    top = max(Counter(actual).values())

    _require(
        top <= MAX_FREQUENCY,
        "单一答案出现过于频繁",
    )

    return actual, top


def self_test():
    """
    每个 kind × complexity 生成 200 场。

    每场检查全部 20 种变化方案：
        None 和 6..24。

    合计：
        2400 套基础考试；
        48000 条完整答案历史；
        1728000 个轮次。
    """
    number_of_exams = 0
    number_of_histories = 0

    for kind in range(1, 5):
        for complexity in range(1, 4):
            distributions = {
                s: Counter() for s in CHANGES
            }

            top_totals = Counter()
            top_worst = Counter()

            memory_hits = 0
            memory_coverage = 0

            for seed in range(200):
                exam = generate(kind, complexity, seed)

                repeated = generate(
                    kind, complexity, seed
                )

                _require(
                    exam == repeated,
                    "相同参数未产生相同结果",
                )

                public = exam["public"]
                private = exam["private"]

                _check_public(
                    public, kind, complexity
                )

                _require(
                    set(exam) == {"public", "private"},
                    "考试顶层字段错误",
                )

                _require(
                    set(private) == {
                        "old_rule",
                        "new_rule",
                        "old_answers",
                        "new_answers",
                    },
                    "私有字段错误",
                )

                _require(
                    (
                        private["old_rule"],
                        private["new_rule"],
                    ) in _moves(kind),
                    "生成了范围外规则组合",
                )

                for q in public:
                    row = _row(q)

                    for rule in RULES:
                        _require(
                            row[rule] == _oracle(q, rule),
                            "规则计算器与独立计算不一致",
                        )

                for change_round in CHANGES:
                    actual, top = _test_one_history(
                        exam, change_round, kind
                    )

                    distributions[change_round].update(
                        actual
                    )

                    top_totals[change_round] += top

                    top_worst[change_round] = max(
                        top_worst[change_round], top
                    )

                    if change_round is None:
                        hits, coverage = _memory_score(
                            public, actual
                        )
                        memory_hits += hits
                        memory_coverage += coverage

                    number_of_histories += 1

                number_of_exams += 1

            denominator = 200 * ROUNDS

            _require(
                memory_hits / denominator < 0.30,
                "纯记忆基线过高",
            )

            print(
                f"\n[A] kind={kind}, "
                f"complexity={complexity}, "
                f"基础考试=200, 完整历史=4000"
            )

            print(
                "确定性、公开字段、标准答案、判分、"
                "旧规则识别、推翻时限、有效题数：通过"
            )

            print(
                f"不变场纯记忆正确率="
                f"{memory_hits / denominator:.4%}, "
                f"记忆覆盖率="
                f"{memory_coverage / denominator:.4%}"
            )

            for s in CHANGES:
                freq = distributions[s]

                distribution = {
                    x: freq[x] for x in range(10)
                }

                global_best = max(freq.values()) / denominator
                mean_best = top_totals[s] / denominator
                worst_best = top_worst[s] / ROUNDS

                print(
                    f"change={str(s):>4} "
                    f"总体最佳常猜={global_best:.4%} "
                    f"逐场最佳常猜均值={mean_best:.4%} "
                    f"逐场最坏={worst_best:.4%} "
                    f"答案分布={distribution}"
                )

    print(
        f"\n[A] 全部自检完成："
        f"{number_of_exams} 套基础考试，"
        f"{number_of_histories} 条历史。"
    )


if __name__ == "__main__":
    self_test()
