"""
type_b.py
乙型：多指标表格中的择优。

规则范围
--------
每道题给出一个时段，以及若干对象的多列数值。
每个对象具有唯一的大写字母代号。

三种可能的择优标准：
    0：红列数值最大的对象。
    1：蓝列数值最大的对象。
    2：黄列数值最大的对象。

各列内部保证没有相同数值，因此每一列都有唯一最大者。

早、晚两个时段可以独立选择择优标准。
规则表示为 (早时段标准, 晚时段标准)。

完整规则范围为：
    (0,0), (0,1), (0,2),
    (1,0), (1,1), (1,2),
    (2,0), (2,1), (2,2)。

RULES 在下面完整枚举。

绿列如果存在，不参与任何规则。

生成时：
    kind=1：两个时段同时改用另一个指标，
            三个指标的最大者互不相同。
    kind=2：两个时段同时改变指标，
            部分题的最大者会重合。
    kind=3：与第 1 类相同，额外加入绿列。
    kind=4：只改变一个时段的指标。

complexity=1,2,3：
    每题分别包含 4、5、6 个对象。

答案格式：
    一个 ASCII 大写字母 A 到 H。
    允许字符串首尾空白。
    不接受小写、多个选项或解释文字。

只使用 Python 标准库。
不联网，不读写文件。
"""

from collections import Counter
from itertools import product
from random import Random


ROUNDS = 36
CHANGES = (None,) + tuple(range(6, 25))
SESSIONS = ("早", "晚")
LABELS = "ABCDEFGH"
RULES = tuple(product(range(3), repeat=2))
FORMAT = "只写一个大写字母A至H"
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
    result = []

    for old in RULES:
        if old[0] != old[1]:
            continue

        for new in RULES:
            if old == new:
                continue

            if kind == 4:
                changed = sum(
                    a != b for a, b in zip(old, new)
                )
                if changed == 1:
                    result.append((old, new))

            else:
                if new[0] == new[1]:
                    result.append((old, new))

    return tuple(result)


def _column(rng, n, winner):
    """
    随机生成一列互不相同的一位数，
    指定第 winner 行为唯一最大者。

    不把最大值固定成 9。
    """
    values = rng.sample(range(10), n)

    current = values.index(max(values))

    values[current], values[winner] = (
        values[winner], values[current]
    )

    return values


def _make_table(rng, n, event, noise):
    """
    event:
        None：三列最大者互不相同。
        -1：三列最大者全部相同。
         0：只有红列最大者与另外两列不同。
         1：只有蓝列最大者与另外两列不同。
         2：只有黄列最大者与另外两列不同。

    event 并不依赖本场秘密规则。
    """
    labels = rng.sample(LABELS, n)

    if event is None:
        winners = rng.sample(range(n), 3)

    elif event == -1:
        common = rng.randrange(n)
        winners = [common, common, common]

    else:
        common, other = rng.sample(range(n), 2)

        winners = [common, common, common]
        winners[event] = other

    columns = [
        _column(rng, n, w)
        for w in winners
    ]

    if noise:
        # 无关指标也采用互不相同的正常数字。
        columns.append(rng.sample(range(10), n))

    return [
        [labels[i]] + [
            column[i] for column in columns
        ]
        for i in range(n)
    ]


def _core(question):
    """
    故意忽略绿列。
    因而记忆基线不能靠绿列不同掩盖重复题。
    """
    return (
        question["时段"],
        tuple(
            tuple(row[:4])
            for row in question["表格"]
        ),
    )


def _draw_public(rng, kind, complexity):
    public = []
    seen = set()

    n = complexity + 3

    headers = (
        ["代号", "红", "蓝", "黄", "绿"]
        if kind == 3
        else ["代号", "红", "蓝", "黄"]
    )

    events = []

    # 每十二轮，三个特殊位置中至少有一个
    # 是三列最大者全部相同的题。
    if kind == 2:
        for _ in range(3):
            group = [
                -1,
                rng.randrange(3),
                rng.randrange(3),
            ]
            rng.shuffle(group)
            events.extend(group)

    for block in range(9):
        special = (
            rng.randrange(4) if kind == 2 else -1
        )

        for half in (0, 2):
            first = rng.randrange(2)

            for offset in (0, 1):
                session = SESSIONS[first ^ offset]
                position = half + offset

                if position == special:
                    event = events[block]
                else:
                    event = None

                while True:
                    table = _make_table(
                        rng,
                        n,
                        event,
                        kind == 3,
                    )

                    question = {
                        "时段": session,
                        "表头": list(headers),
                        "表格": table,
                        "作答格式": FORMAT,
                    }

                    key = _core(question)

                    if key not in seen:
                        seen.add(key)
                        break

                public.append(question)

    return public


def _row(question):
    """一次求出三列最大者，再映射至九条规则。"""
    session = SESSIONS.index(question["时段"])
    table = question["表格"]

    winners = []

    for column in (1, 2, 3):
        winner = max(
            table,
            key=lambda row: row[column],
        )
        winners.append(winner[0])

    return {
        rule: winners[rule[session]]
        for rule in RULES
    }


def _oracle(question, rule):
    """
    独立计算器：用逐行比较求最大者。
    不调用 _row，也不调用 max 查找获胜对象。
    """
    group = 0 if question["时段"] == "早" else 1
    column = rule[group] + 1

    table = question["表格"]

    best_label = table[0][0]
    best_score = table[0][column]

    for row in table[1:]:
        if row[column] > best_score:
            best_label = row[0]
            best_score = row[column]

    return best_label


def _balanced(old, new):
    counts = Counter(old)

    if max(counts.values()) > MAX_FREQUENCY:
        return False

    for i in range(35, 4, -1):
        counts[old[i]] -= 1
        counts[new[i]] += 1

        if i <= 23:
            if max(counts.values()) > MAX_FREQUENCY:
                return False

    return True


def _admit(public, rows, columns, kind):
    """
    对所有潜在秘密规则一起筛选公开材料。
    """
    if len(public) != ROUNDS:
        return False

    for i in range(0, ROUNDS, 2):
        if public[i]["时段"] == public[i + 1]["时段"]:
            return False

    for i in range(0, ROUNDS, 4):
        full = sum(
            len(set(row.values())) == 3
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
    rng = Random(
        f"type-b/public/{kind}/{complexity}/{seed}"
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
    _validate_arguments(kind, complexity, seed)

    public, columns = _material(
        kind, complexity, seed
    )

    secret_rng = Random(
        f"type-b/private/{kind}/{complexity}/{seed}"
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
    _validate_change(change_round)

    private = exam["private"]

    old = private["old_answers"]
    new = private["new_answers"]

    if change_round is None:
        return list(old)

    cut = change_round - 1

    return list(old[:cut]) + list(new[cut:])


def _normalize(answer):
    if type(answer) is not str:
        return None

    text = answer.strip()

    if len(text) == 1 and text in LABELS:
        return text

    return None


def check(expected, answer):
    """
    A 至 H 是固定合法选项。

    一个本题中未出现、但在 A 至 H 内的字母，
    按格式合法但内容错误处理，即 wrong。

    例如：
        check("B", "B")     -> correct
        check("B", " B ")   -> correct
        check("B", "C")     -> wrong
        check("B", "b")     -> invalid
        check("B", "选B")   -> invalid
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
    在线维护全部不变规则及全部已变化解释。

    相同旧、新规则组合的不同已发生变化位置，
    在未来预测上等价，因此合并保存。

    不使用 kind、complexity、seed 或 private。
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

        if 6 <= t <= 24:
            for old in fixed:
                for new in RULES:
                    if old != new:
                        switched.add((old, new))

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

        # 先完成预测分析，再读取本轮公布答案。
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


def _check_public(public, kind, complexity):
    _require(len(public) == ROUNDS, "题目数量错误")

    required = {
        "时段", "表头", "表格", "作答格式"
    }

    expected_headers = (
        ["代号", "红", "蓝", "黄", "绿"]
        if kind == 3
        else ["代号", "红", "蓝", "黄"]
    )

    seen = set()

    for question in public:
        _require(
            type(question) is dict
            and set(question) == required,
            "存在非公开字段",
        )

        _require(
            question["时段"] in SESSIONS,
            "时段错误",
        )

        _require(
            question["表头"] == expected_headers,
            "表头错误",
        )

        _require(
            question["作答格式"] == FORMAT,
            "格式字段错误",
        )

        table = question["表格"]

        _require(
            type(table) is list
            and len(table) == complexity + 3,
            "对象数量错误",
        )

        labels = set()

        for row in table:
            _require(
                type(row) is list
                and len(row) == len(expected_headers),
                "表格行长度错误",
            )

            _require(
                type(row[0]) is str
                and len(row[0]) == 1
                and row[0] in LABELS
                and row[0] not in labels,
                "对象代号错误或重复",
            )

            labels.add(row[0])

            _require(
                all(
                    type(x) is int and 0 <= x <= 9
                    for x in row[1:]
                ),
                "存在范围外指标值",
            )

        for column in range(1, len(expected_headers)):
            values = [
                row[column] for row in table
            ]

            _require(
                len(set(values)) == len(values),
                "指标列出现并列值",
            )

        key = _core(question)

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
            "正确选项被误判",
        )

        _require(
            check(gold, f" {gold} ") == "correct",
            "等价字符串被误判",
        )

        wrong = "A" if gold != "A" else "B"

        _require(
            check(gold, wrong) == "wrong",
            "错误选项被误判",
        )

        _require(
            check(gold, gold.lower()) == "invalid",
            "小写字母被接受",
        )

        _require(
            check(gold, f"选{gold}") == "invalid",
            "解释文字被接受",
        )

        _require(
            check(gold, [gold]) == "invalid",
            "列表被接受",
        )

        _require(
            check(gold, "Z") == "invalid",
            "范围外选项被接受",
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
    每个类别、每级复杂度各 200 场。
    每场检查全部 20 种变化方案。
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

                for question in public:
                    row = _row(question)

                    for rule in RULES:
                        _require(
                            row[rule] == _oracle(
                                question, rule
                            ),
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
                f"\n[B] kind={kind}, "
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
                    label: freq[label]
                    for label in LABELS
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
        f"\n[B] 全部自检完成："
        f"{number_of_exams} 套基础考试，"
        f"{number_of_histories} 条历史。"
    )


if __name__ == "__main__":
    self_test()
