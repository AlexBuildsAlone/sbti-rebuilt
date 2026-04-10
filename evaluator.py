"""人格评判大师 —— AI 评判核心。

从 agents/ 目录加载 SOUL + IDENTITY + SKILLS，拼成 system prompt，
调用 OpenAI 兼容接口生成结构化的人格评判 JSON。

环境变量（由 RunJobs App Container 自动注入）：
  OPENAI_API_KEY
  OPENAI_BASE_URL
  MODEL_NAME（可选，默认 gpt-4o-mini）
"""

import json
import os

# Lazy init：避免在没有环境变量时 import 就崩溃（便于本地静态检查）
_client = None
_system_prompt_cache = None


def _get_client():
    global _client
    if _client is None:
        from openai import OpenAI
        _client = OpenAI(
            api_key=os.environ["OPENAI_API_KEY"],
            base_url=os.environ["OPENAI_BASE_URL"],
        )
    return _client


def load_agent_prompt():
    """拼接 agents/SOUL.md + IDENTITY.md + 所有 SKILLS/*.md 成 system prompt。"""
    global _system_prompt_cache
    if _system_prompt_cache is not None:
        return _system_prompt_cache

    parts = []
    base = os.path.join(os.path.dirname(__file__), "agents")

    for f in ["SOUL.md", "IDENTITY.md"]:
        path = os.path.join(base, f)
        with open(path, encoding="utf-8") as fp:
            parts.append(fp.read())

    skills_dir = os.path.join(base, "SKILLS")
    if os.path.isdir(skills_dir):
        for name in sorted(os.listdir(skills_dir)):
            if not name.endswith(".md"):
                continue
            with open(os.path.join(skills_dir, name), encoding="utf-8") as fp:
                parts.append(fp.read())

    _system_prompt_cache = "\n\n---\n\n".join(parts)
    return _system_prompt_cache


OUTPUT_SCHEMA_HINT = """输出 JSON schema（严格遵守，不要包裹在 markdown 代码块里）：
{
  "original_baseline": { ...原样回传 baseline 字段... },
  "ai_evaluation": {
    "headline": "一句话钩子，不超过 15 字",
    "core_insight": "一段话总领，描述这个人的整体结构",
    "contradictions": [
      {
        "dims": ["E2", "E1"],
        "label": "高投入 + 高警觉型依恋",
        "explanation": "...",
        "original_missed": "原版会怎么错过这一点"
      }
    ],
    "driving_force": "一段话，讲这些矛盾背后的驱动力",
    "context_shifts": "一段话，讲这个人在不同情境下会怎么漂移",
    "easter_egg": null 或 {"name": "...", "desc": "...", "theme": "dark"}
  },
  "next_steps": [
    {"title": "本周试一次", "detail": "..."},
    {"title": "本月留一个空间", "detail": "..."},
    {"title": "长期问自己", "detail": "..."}
  ],
  "followup_questions": []
}

约束：
- contradictions 数组长度：2 到 4
- next_steps 数组长度：必须等于 3
- followup_questions 数组长度：0 到 2（绝大多数情况是 0）
- headline 不超过 15 字
"""


def evaluate_persona(raw_scores, levels, vector, baseline, easter_egg,
                     dimensions, personas, skip_followup=False):
    """调用 AI 生成人格评判。

    Args:
        raw_scores: {"S1": 5, ...} 原始分
        levels: {"S1": "H", ...} L/M/H
        vector: [3, 2, 1, ...] 向量
        baseline: scoring.run_baseline_distance() 的结果
        easter_egg: easter_egg.detect_easter_egg() 的结果（None 或 dict）
        dimensions: data/dimensions.json
        personas: data/personas.json
        skip_followup: 如果 True，强制不生成追问（用于 followup 重跑）

    Returns:
        dict: AI 返回的评判 JSON
    """
    client = _get_client()
    system_prompt = load_agent_prompt()

    # 精简 personas 只传 code + cn + intro，避免 prompt 过长
    slim_personas = [
        {"code": p["code"], "cn": p["cn"], "intro": p.get("intro", "")}
        for p in personas
    ]

    user_payload = {
        "raw_scores": raw_scores,
        "levels": levels,
        "vector": vector,
        "dimension_meta": dimensions.get("meta", {}),
        "dimension_explanations": dimensions.get("explanations", {}),
        "original_baseline": baseline,
        "original_personas_catalog": slim_personas,
        "easter_egg_triggered": easter_egg,
        "skip_followup": skip_followup,
    }

    user_content = (
        "请基于以下数据给出评判。严格按 JSON 格式输出，"
        "不要包裹在 markdown 代码块里，不要输出 JSON 以外的任何文字。\n\n"
        f"数据：\n{json.dumps(user_payload, ensure_ascii=False, indent=2)}\n\n"
        f"{OUTPUT_SCHEMA_HINT}"
    )

    if skip_followup:
        user_content += "\n\n注意：本次是追问后的重跑，followup_questions 必须返回空数组 []。"

    model = os.environ.get("MODEL_NAME", "gpt-4o-mini")

    # 两次尝试：第一次带 response_format，失败则去掉重试
    last_err = None
    for attempt in range(2):
        try:
            kwargs = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content},
                ],
                "temperature": 0.7,
            }
            if attempt == 0:
                kwargs["response_format"] = {"type": "json_object"}

            response = client.chat.completions.create(**kwargs)
            content = response.choices[0].message.content.strip()

            # 容错：如果模型还是输出了 markdown fence，剥掉
            if content.startswith("```"):
                content = content.split("```", 2)[1]
                if content.startswith("json"):
                    content = content[4:]
                content = content.strip()
                if content.endswith("```"):
                    content = content[:-3].strip()

            result = json.loads(content)
            return _validate_and_fill(result, baseline)
        except Exception as e:
            last_err = e
            continue

    # 两次都失败：降级返回只有 baseline 的结果
    return _fallback_result(baseline, str(last_err))


def _validate_and_fill(result, baseline):
    """宽松校验 + 缺失字段补默认值。"""
    if not isinstance(result, dict):
        return _fallback_result(baseline, "AI returned non-dict")

    # 保证 original_baseline 一定回传
    result["original_baseline"] = baseline

    ai = result.get("ai_evaluation") or {}
    if not isinstance(ai, dict):
        ai = {}

    ai.setdefault("headline", baseline.get("cn_name", "未命名结构"))
    ai.setdefault("core_insight", "")
    ai.setdefault("contradictions", [])
    ai.setdefault("driving_force", "")
    ai.setdefault("context_shifts", "")
    ai.setdefault("easter_egg", None)
    result["ai_evaluation"] = ai

    # next_steps 保证恰好 3 条
    next_steps = result.get("next_steps") or []
    if not isinstance(next_steps, list):
        next_steps = []
    while len(next_steps) < 3:
        next_steps.append({
            "title": "留一个空白",
            "detail": "给自己留一点不做判断的时间，让结构自己说话。",
        })
    result["next_steps"] = next_steps[:3]

    result.setdefault("followup_questions", [])
    if not isinstance(result["followup_questions"], list):
        result["followup_questions"] = []

    return result


def _fallback_result(baseline, err_msg):
    """AI 调用两次都失败时的降级结果。"""
    return {
        "original_baseline": baseline,
        "ai_evaluation": {
            "headline": baseline.get("cn_name", "评判暂时不可用"),
            "core_insight": (
                "人格评判大师暂时没能生成结构化解读——"
                "先看一眼原版 baseline 的结果作为参考。你也可以稍后再试一次。"
            ),
            "contradictions": [],
            "driving_force": "",
            "context_shifts": "",
            "easter_egg": None,
        },
        "next_steps": [
            {"title": "稍后重试", "detail": "AI 评判层暂时不可用，稍后再答一遍看看。"},
            {"title": "先看 baseline", "detail": f"原版判你为 {baseline.get('cn_name', '未命名')}，相似度 {baseline.get('similarity', 0)}%。"},
            {"title": "自己感受", "detail": "原版结果像你吗？不像的地方是什么？"},
        ],
        "followup_questions": [],
        "_error": err_msg,
    }
