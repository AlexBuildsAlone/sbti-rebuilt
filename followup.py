"""AI 反向追问 —— 合并 followup 答案后重跑评判。

前端用法：
1. 第一次 POST /api/evaluate，如果返回的 followup_questions 非空，
   前端渲染追问题，让用户回答
2. 用户答完后 POST /api/followup，把 original_answers + followup_answers 一起传上来
3. 本模块把两份答案合并后重跑 evaluate_persona，强制 skip_followup=True
"""

from evaluator import evaluate_persona
from scoring import compute_scores, run_baseline_distance
from easter_egg import detect_easter_egg


def generate_followup_evaluation(payload, questions, dimensions, personas):
    """合并 followup 答案后重跑评判。

    Args:
        payload: {"original_answers": {...}, "followup_answers": {...},
                  "followup_questions": [...]}
        questions: 原 30 题
        dimensions: dimensions.json
        personas: personas.json

    Returns:
        dict: 重跑后的完整评判结果（followup_questions 被强制清空）
    """
    original = payload.get("original_answers", {}) or {}
    followup = payload.get("followup_answers", {}) or {}
    followup_qs = payload.get("followup_questions", []) or []

    # 合并答案
    merged = {**original, **followup}

    # 合并题目：把追问题加进 questions 列表以参与打分
    merged_questions = list(questions)
    for fq in followup_qs:
        if isinstance(fq, dict) and fq.get("id") and fq.get("dim"):
            merged_questions.append(fq)

    raw, levels, vector = compute_scores(merged, merged_questions, dimensions)
    baseline = run_baseline_distance(vector, personas)
    egg = detect_easter_egg(levels)

    result = evaluate_persona(
        raw_scores=raw,
        levels=levels,
        vector=vector,
        baseline=baseline,
        easter_egg=egg,
        dimensions=dimensions,
        personas=personas,
        skip_followup=True,
    )

    # 强制清空，防止无限追问循环
    result["followup_questions"] = []
    return result
