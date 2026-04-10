"""原版 SBTI 的 15 维打分 + 曼哈顿距离算法。

保留作为 baseline——前端会用一行小字展示"原版会把你判为 XX"作为对照组。
纯本地逻辑，不依赖 AI。
"""

DIM_ORDER = [
    "S1", "S2", "S3",
    "E1", "E2", "E3",
    "A1", "A2", "A3",
    "Ac1", "Ac2", "Ac3",
    "So1", "So2", "So3",
]

LEVEL_TO_NUM = {"L": 1, "M": 2, "H": 3}
NUM_TO_LEVEL = {1: "L", 2: "M", 3: "H"}


def compute_scores(answers, questions, dimensions):
    """把答案聚合成 15 维分数。

    Args:
        answers: {question_id: int_value} 例如 {"q1": 2, "q2": 3, ...}
        questions: data/questions.json 加载的题目列表
        dimensions: data/dimensions.json 加载的维度元数据

    Returns:
        (raw_scores, levels, vector):
          raw_scores: {"S1": 5, "S2": 4, ...} 每维 2-6 的原始分
          levels: {"S1": "H", "S2": "M", ...} L/M/H 等级
          vector: [3, 2, 1, ...] 长度 15 的数值向量（L=1, M=2, H=3），顺序按 DIM_ORDER
    """
    raw = {d: 0 for d in DIM_ORDER}
    for q in questions:
        dim = q["dim"]
        qid = q["id"]
        val = int(answers.get(qid, 0))
        raw[dim] += val

    levels = {}
    for d in DIM_ORDER:
        v = raw[d]
        if v <= 3:
            levels[d] = "L"
        elif v == 4:
            levels[d] = "M"
        else:
            levels[d] = "H"

    vector = [LEVEL_TO_NUM[levels[d]] for d in DIM_ORDER]
    return raw, levels, vector


def run_baseline_distance(user_vector, personas):
    """原版的曼哈顿距离算法——保留作为对照组。

    对每个预设人格计算 sum(|user[i] - persona[i]|)，取距离最小的那个。
    相似度 = (1 - distance / 30) * 100
    如果最高相似度 < 60%，降级到 HHHH 傻乐者。

    Args:
        user_vector: [int] 长度 15 的用户向量
        personas: data/personas.json 加载的人格列表

    Returns:
        dict: 单个最优人格，包含 type_code / cn_name / similarity / one_liner 等字段
    """
    ranked = []
    for p in personas:
        pattern = p.get("pattern")
        if not pattern:  # HHHH 等 fallback 人格没有 pattern
            continue

        # 原版 pattern 形如 "HHH-HMH-MHH-HHH-MHM"，去掉分隔符
        pv = [LEVEL_TO_NUM[c] for c in pattern.replace("-", "")]
        if len(pv) != 15:
            continue

        distance = sum(abs(a - b) for a, b in zip(user_vector, pv))
        exact = sum(1 for a, b in zip(user_vector, pv) if a == b)
        similarity = max(0, round((1 - distance / 30) * 100))

        ranked.append({
            "code": p["code"],
            "cn": p["cn"],
            "intro": p.get("intro", ""),
            "desc": p.get("desc", ""),
            "distance": distance,
            "exact": exact,
            "similarity": similarity,
        })

    if not ranked:
        return {
            "type_code": "HHHH",
            "cn_name": "傻乐者",
            "similarity": 0,
            "one_liner": "数据不足以定位",
            "fallback": True,
        }

    ranked.sort(key=lambda x: (x["distance"], -x["exact"], -x["similarity"]))
    best = ranked[0]

    # 原版阈值：相似度 < 60% 降级到 HHHH 傻乐者
    if best["similarity"] < 60:
        return {
            "type_code": "HHHH",
            "cn_name": "傻乐者",
            "similarity": best["similarity"],
            "one_liner": "原版算法找不到足够接近的模板，只好给你发个傻乐者兜底",
            "fallback": True,
            "closest_was": best["code"],
        }

    return {
        "type_code": best["code"],
        "cn_name": best["cn"],
        "similarity": best["similarity"],
        "one_liner": best.get("intro", ""),
        "fallback": False,
    }
