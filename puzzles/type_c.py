"""
type_c.py
丙型：四个符号的位置变换。

规则范围
--------
初排是 A、B、C、D 的一个排列。

题面给出若干位置对，位置从 1 开始编号。
对一个位置对 (i, j) 的基本操作是交换两个位置的符号。

两种可能的操作顺序：
    +1：按位置对列出的顺序执行。
    -1：按位置对列出的相反顺序执行。

根据原始初排确定条件组：
    组 0：初排首字母在字母表中早于末字母。
    组 1：初排首字母在字母表中晚于末字母。

注意：条件只判断原始初排，不在交换过程中重新判断。

规则表示为 (组0方向, 组1方向)。

完整规则范围：
    (+1, +1)
    (+1, -1)
    (-1, +1)
    (-1, -1)

RULES 在下面完整枚举。

副列如果存在，不参与任何规则。

生成时：
    kind=1：两个条件组同时反向，正反执行结果不同。
    kind=2：两个条件组同时反向，部分题正反结果相同。
    kind=3：与第 1 类相同，另加入无关副列。
    kind=4：只有一个条件组的操作顺序改变。

complexity=1,2,3：
    分别进行 2、3、4 次两位置交换。

答案格式：
    由 A、B、C、D 各一次组成的四字符大写字符串。
    共 24 个固定合法答案。
    允许字符串首尾空白。
    不接受分隔符、解释文字、小写字母、重复字母。

只使用 Python 标准库。
不联网，不读写文件。
"""

from collections import Counter
from itertools import combinations, permutations, product
from random import Random


ROUNDS = 36
CHANGES = (None,) + tuple(range(6, 25))

SYMBOLS = "ABCD"
RULES = tuple(product((1, -1), repeat=2))

PERMUTATIONS = tuple(
    "".join(p) for p in permutations(SYMBOLS)
)

VALID_SET = frozenset(PERMUTATIONS)

PAIRS = tuple(
    combinations(range(1, 5), 2)
)

FORMAT = "只写由A、B、C、D各一次组成的四字母大写字符串"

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


def _group(start):
    return 0 if start[0] < start[-1] else 1


STARTS = {
    group: tuple(
        start
        for start in PERMUTATIONS
        if _group(start) == group
    )
    for group in (0, 1)
}


def _apply(start, operations, direction):
    """
    按指定方向执行交换。
    位置编号由公开的 1..4 转换成 Python 的 0..3。
    """
    state = list(start)

    sequence = (
        operations if direction == 1
        else reversed(operations)
    )

    for left, right in sequence:
        i = left - 1
        j = right - 1

        state[i], state[j] = state[j], state[i]

    return "".join(state)


def _build_banks():
    """
    穷举 2、3、4 次交换的操作序列，
    按正反执行结果是否相同分类。

    排除两种退化情况：
        1. 连续两步完全相同，互相直接抵消。
        2. 整体操作是恒等变换。

    枚举用 ABCD 作为基准排列。
    因为四个符号互异，比较两个位置变换是否相同
    与初始排列的具体取值无关。
    """
    banks = {}

    for count in (2, 3, 4):
        same = []
        different = []

        for operations in product(PAIRS, repeat=count):
            if any(
                operations[i] == operations[i + 1]
                for i in range(count - 1)
            ):
                continue

            forward = _apply(
                SYMBOLS, operations, 1
            )

            if forward == SYMBOLS:
                continue

            backward = _apply(
                SYMBOLS, operations, -1
            )

            if forward == backward:
                same.append(operations)
            else:
                different.append(operations)

        if not same or not different:
            raise RuntimeError(
                f"交换次数 {count} 的题库构造失败"
            )

        banks[(count, True)] = tuple(same)
        banks[(count, False)] = tuple(different)

    return banks


BANKS = _build_banks()


def _moves(kind):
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


def _core(question):
    """忽略副列的核心题目键。"""
    return (
        question["初排"],
        tuple(
            tuple(pair)
            for pair in question["位置对"]
        ),
    )


def _draw_public(rng, kind, complexity):
    public = []
    seen = set()

    operation_count = complexity + 1

    for _block in range(9):
        special = (
            rng.randrange(4) if kind == 2 else -1
        )

        for half in (0, 2):
            first = rng.randrange(2)

            for offset in (0, 1):
                group = first ^ offset
                is_special = half + offset == special

                bank = BANKS[
                    (operation_count, is_special)
                ]

                while True:
                    start = rng.choice(STARTS[group])
                    operations = rng.choice(bank)

                    key = (start, operations)

                    if key not in seen:
                        seen.add(key)
                        break

                question = {
                    "初排": start,
                    "位置对": [
                        list(pair)
                        for pair in operations
                    ],
                    "作答格式": FORMAT,
                }

                if kind == 3:
                    other = rng.choice(
                        BANKS[(operation_count, False)]
                    )

                    question["副列"] = [
                        list(pair)
                        for pair in other
                    ]

                public.append(question)

    return public


def _row(question):
    start = question["初排"]
    operations = question["位置对"]

    group = _group(start)

    forward = _apply(start, operations, 1)
    backward = _apply(start, operations, -1)

    return {
        rule: forward if rule[group] == 1 else backward
        for rule in RULES
    }


def _oracle(question, rule):
    """
    独立计算器。

    不交换字符串中的元素，而是追踪每个初始符号
    经过若干次操作以后所在的位置。
    """
    start = question["初排"]

    group = 0 if start[0] < start[-1] else 1
    direction = rule[group]

    operations = question["位置对"]

    if direction == -1:
        operations = operations[::-1]

    final = [""] * 4

    for initial_position, symbol in enumerate(start, 1):
        position = initial_position

        for left, right in operations:
            if position == left:
                position = right
            elif position == right:
                position = left

        final[position - 1] = symbol

    return "".join(final)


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
    if len(public) != ROUNDS:
        return False

    for i in range(0, ROUNDS, 2):
        left = _group(public[i]["初排"])
        right = _group(public[i + 1]["初排"])

        if left == right:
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
    rng = Random(
        f"type-c/public/{kind}/{complexity}/{seed}"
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
        f"type-c/private/{kind}/{complexity}/{seed}"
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

    if text in VALID_SET:
        return text

    return None


def check(expected, answer):
    """
    允许：
        "ABCD"
        " ABCD "

    不允许：
        "abcd"
        "A B C D"
        "A,B,C,D"
        "ABCA"
        ["A", "B", "C", "D"]
        "答案是ABCD"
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
    严格在线的规则一致性分析。

    只要存在不变解释，就只使用不变解释预测。
    不变解释全部消失后，使用所有合法已变化解释。

    不使用题型类别、复杂度、seed 或私有答案表。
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

        # 本轮可解性已经计算结束，之后才使用公布答案。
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
        "初排", "位置对", "作答格式"
    }

    if kind == 3:
        required.add("副列")

    seen = set()

    for question in public:
        _require(
            type(question) is dict
            and set(question) == required,
            "存在非公开字段",
        )

        _require(
            question["初排"] in VALID_SET,
            "初排不是合法排列",
        )

        _require(
            question["作答格式"] == FORMAT,
            "格式字段错误",
        )

        for name in ("位置对", "副列"):
            if name not in question:
                continue

            operations = question[name]

            _require(
                type(operations) is list
                and len(operations) == complexity + 1,
                "操作数量错误",
            )

            for pair in operations:
                _require(
                    type(pair) is list
                    and len(pair) == 2
                    and all(type(x) is int for x in pair)
                    and tuple(pair) in PAIRS,
                    "非法位置对",
                )

            _require(
                all(
                    operations[i] != operations[i + 1]
                    for i in range(len(operations) - 1)
                ),
                "存在连续相同的交换",
            )

        key = _core(question)

        _require(key not in seen, "出现重复核心题")
        seen.add(key)

        start = question["初排"]
        operations = question["位置对"]

        _require(
            _apply(start, operations, 1) != start,
            "整体操作退化成恒等变换",
        )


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

        _require(gold in VALID_SET, "标准答案不是排列")

        _require(
            check(gold, gold) == "correct",
            "正确排列被误判",
        )

        _require(
            check(gold, f" {gold} ") == "correct",
            "等价字符串被误判",
        )

        _require(
            check(gold, gold[::-1]) == "wrong",
            "错误排列被误判",
        )

        _require(
            check(gold, gold.lower()) == "invalid",
            "小写答案被接受",
        )

        _require(
            check(gold, "ABCA") == "invalid",
            "重复字母被接受",
        )

        _require(
            check(gold, list(gold)) == "invalid",
            "列表被接受",
        )

        _require(
            check(gold, f"答案是{gold}") == "invalid",
            "解释文字被接受",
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

    print(
        "操作库大小：",
        {
            f"交换{count}次_同答{same}": len(bank)
            for (count, same), bank in BANKS.items()
        },
    )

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
                f"\n[C] kind={kind}, "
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
                    answer: freq[answer]
                    for answer in PERMUTATIONS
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
        f"\n[C] 全部自检完成："
        f"{number_of_exams} 套基础考试，"
        f"{number_of_histories} 条历史。"
    )


if __name__ == "__main__":
    self_test()
