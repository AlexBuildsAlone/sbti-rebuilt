"""彩蛋触发判定——纯本地逻辑，不调用 AI。

只判断是否触发、触发什么类型；触发后把结果传给 evaluator.py 的 prompt，
由 AI 生成具体的彩蛋名字和文案。
"""


def detect_easter_egg(levels):
    """根据 15 维的 L/M/H 分布判断是否触发彩蛋。

    Args:
        levels: {"S1": "L", "S2": "M", ...}

    Returns:
        None（未触发）或 dict（触发），形如：
        {"name": "彩蛋类型 slug", "trigger": "all_high", "hint": "提示语"}
    """
    values = list(levels.values())
    counts = {
        "L": values.count("L"),
        "M": values.count("M"),
        "H": values.count("H"),
    }

    if counts["H"] == 15:
        return {
            "trigger": "all_high",
            "hint": "全 H 战神 —— 要么人生赢家，要么答题时习惯性选'最好的'",
        }

    if counts["L"] == 15:
        return {
            "trigger": "all_low",
            "hint": "全 L 躺平神 —— 要么处于低谷期，要么答题时故意选'最烂的'",
        }

    if counts["M"] >= 8:
        return {
            "trigger": "all_medium",
            "hint": "M 字头缝合怪 —— 大量维度落在中间，是平衡还是模糊？",
        }

    contradiction_count = count_contradictions(levels)
    if contradiction_count >= 5:
        return {
            "trigger": "high_contradiction",
            "hint": f"高矛盾指数 —— 检测到 {contradiction_count} 组反常组合，AI 需要现取一个独特名字",
            "contradiction_count": contradiction_count,
        }

    return None


def count_contradictions(levels):
    """统计反常组合数量。

    这是一组经验规则，不追求穷尽——命中 5 个以上就算"高矛盾"。
    """
    count = 0

    # 1. 高投入 + 高警觉
    if levels.get("E2") == "H" and levels.get("E1") == "L":
        count += 1

    # 2. 自我三高 + 情感/世界观/社交 至少两低
    s_all_high = all(levels.get(d) == "H" for d in ["S1", "S2", "S3"])
    outward_lows = sum(
        1 for d in ["E1", "A1", "So1"] if levels.get(d) == "L"
    )
    if s_all_high and outward_lows >= 2:
        count += 1

    # 3. 外向孤独症：主动高 + 边界高
    if levels.get("So1") == "H" and levels.get("So2") == "H":
        count += 1

    # 4. 动机高 + 执行低
    if levels.get("Ac1") == "H" and levels.get("Ac3") == "L":
        count += 1

    # 5. 低意义感 + 高进取
    if levels.get("A1") == "L" and levels.get("A3") == "H":
        count += 1

    # 6. 规则反叛 + 秩序依赖
    if levels.get("A2") == "L" and levels.get("Ac3") == "H":
        count += 1

    # 7. 清晰度高但自尊低
    if levels.get("S2") == "H" and levels.get("S1") == "L":
        count += 1

    # 8. 决断快 + 意义低
    if levels.get("Ac2") == "H" and levels.get("A3") == "L":
        count += 1

    # 9. 表达真实度高但主动性低（能切但不愿启动）
    if levels.get("So3") == "H" and levels.get("So1") == "L":
        count += 1

    # 10. 边界独立（E3 H）+ 渴望融合（So2 L）
    if levels.get("E3") == "H" and levels.get("So2") == "L":
        count += 1

    return count
