"""AI 动态题目生成 —— 让 AI 现场出一套 30 题的实验模式。

用途：在前端开启 "动态题目" 开关后，跳过 data/questions.json，
让 AI 根据维度定义现场生成 15 * 2 = 30 道题。
"""

import json
import os


def generate_dynamic_questions(dimensions):
    """请 AI 为 15 个维度各生成 2 道题（共 30 题）。

    Args:
        dimensions: data/dimensions.json 加载的元数据

    Returns:
        list[dict]: 30 题列表，结构和 data/questions.json 一致
    """
    from openai import OpenAI

    client = OpenAI(
        api_key=os.environ["OPENAI_API_KEY"],
        base_url=os.environ["OPENAI_BASE_URL"],
    )

    meta = dimensions.get("meta", {})
    explanations = dimensions.get("explanations", {})
    order = dimensions.get("order", [])

    dim_brief = []
    for code in order:
        m = meta.get(code, {})
        exp = explanations.get(code, {})
        dim_brief.append({
            "code": code,
            "name": m.get("name", code),
            "model": m.get("model", ""),
            "L": exp.get("L", ""),
            "H": exp.get("H", ""),
        })

    prompt = f"""你是人格评判大师，现在客串出题组长。请为以下 15 个维度各生成恰好 2 道题（共 30 题）。

风格要求：
- 接地气、带具体生活场景（如：便秘、窜稀、游戏、逛街、约会、加班、地铁、深夜）
- 可以带一点自嘲和黑色幽默，但不冒犯
- 每题 3 个选项对应 1 / 2 / 3 分
- 1 分 = 该维度的"低表现"（对应下面的 L 描述）
- 3 分 = 该维度的"高表现"（对应下面的 H 描述）
- 2 分 = 中间状态
- 选项文字要具体、有画面感，不要用"认同/中立/不认同"这种干瘪选项

维度定义：
{json.dumps(dim_brief, ensure_ascii=False, indent=2)}

输出要求（严格 JSON，不要 markdown 代码块）：
返回一个对象 {{"questions": [...]}}，其中 questions 是 30 个题目对象的数组，每个对象格式：
{{
  "id": "q1",
  "dim": "S1",
  "text": "题目文本",
  "options": [
    {{"label": "选项A文本", "value": 1}},
    {{"label": "选项B文本", "value": 2}},
    {{"label": "选项C文本", "value": 3}}
  ]
}}

id 从 q1 到 q30 依次编号。dim 必须在维度列表里。每维恰好 2 题。
"""

    model = os.environ.get("MODEL_NAME", "gpt-4o-mini")

    for attempt in range(2):
        try:
            kwargs = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.9,
            }
            if attempt == 0:
                kwargs["response_format"] = {"type": "json_object"}

            response = client.chat.completions.create(**kwargs)
            content = response.choices[0].message.content.strip()

            if content.startswith("```"):
                content = content.split("```", 2)[1]
                if content.startswith("json"):
                    content = content[4:]
                content = content.strip()
                if content.endswith("```"):
                    content = content[:-3].strip()

            data = json.loads(content)
            questions = data.get("questions") if isinstance(data, dict) else data
            if isinstance(questions, list) and len(questions) >= 15:
                return questions
        except Exception:
            continue

    # 动态生成失败：返回空列表，前端应 fallback 到标准题目
    return []
