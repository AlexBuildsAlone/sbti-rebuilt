"""SBTI · 人格评判大师版 —— Flask 入口。

路由：
  GET  /                      首页（答题页 + 结果页）
  GET  /api/questions?mode=   拿题目（standard / dynamic）
  POST /api/evaluate          提交答案，返回评判 JSON
  POST /api/followup          提交追问答案，返回最终评判 JSON
  GET  /api/config            前端读取 config.json（屏蔽敏感字段）
  GET  /admin                 查看历史评判记录（简单口令保护）

环境变量（RunJobs App Container 自动注入）：
  OPENAI_API_KEY
  OPENAI_BASE_URL
  MODEL_NAME（可选）
  PORT（可选，默认 8080）
"""

import datetime
import json
import os
import uuid

from flask import Flask, abort, jsonify, render_template, request

from easter_egg import detect_easter_egg
from evaluator import evaluate_persona
from followup import generate_followup_evaluation
from question_generator import generate_dynamic_questions
from scoring import compute_scores, run_baseline_distance


BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(
    __name__,
    static_folder=os.path.join(BASE_DIR, "static"),
    template_folder=os.path.join(BASE_DIR, "templates"),
)


def _load_json(rel_path):
    with open(os.path.join(BASE_DIR, rel_path), encoding="utf-8") as f:
        return json.load(f)


CONFIG = _load_json("config.json")
QUESTIONS = _load_json("data/questions.json")
DIMENSIONS = _load_json("data/dimensions.json")
PERSONAS = _load_json("data/personas.json")


@app.route("/")
def index():
    return render_template("index.html", config=_public_config())


@app.route("/api/config")
def api_config():
    return jsonify(_public_config())


@app.route("/api/questions")
def api_questions():
    mode = request.args.get("mode", "standard")
    if mode == "dynamic" and CONFIG.get("enable_dynamic_questions", True):
        generated = generate_dynamic_questions(DIMENSIONS)
        if generated:
            return jsonify({"mode": "dynamic", "questions": generated})
        # 生成失败 → 回落到标准题
        return jsonify({"mode": "standard", "questions": QUESTIONS, "fallback_reason": "dynamic_generation_failed"})
    return jsonify({"mode": "standard", "questions": QUESTIONS})


@app.route("/api/evaluate", methods=["POST"])
def api_evaluate():
    body = request.get_json(force=True, silent=True) or {}
    answers = body.get("answers") or {}
    custom_questions = body.get("questions")  # 前端如果用的是 dynamic 题目，把题目一起传回来

    questions = custom_questions if isinstance(custom_questions, list) and custom_questions else QUESTIONS

    raw_scores, levels, vector = compute_scores(answers, questions, DIMENSIONS)
    baseline = run_baseline_distance(vector, PERSONAS)
    egg = detect_easter_egg(levels) if CONFIG.get("enable_easter_egg", True) else None

    ai_result = evaluate_persona(
        raw_scores=raw_scores,
        levels=levels,
        vector=vector,
        baseline=baseline,
        easter_egg=egg,
        dimensions=DIMENSIONS,
        personas=PERSONAS,
    )

    # 如果配置关闭追问 → 强制清空
    if not CONFIG.get("enable_followup", True):
        ai_result["followup_questions"] = []

    record = {
        "session_id": str(uuid.uuid4()),
        "created_at": datetime.datetime.utcnow().isoformat() + "Z",
        "mode": "dynamic" if custom_questions else "standard",
        "raw_scores": raw_scores,
        "levels": levels,
        "answers": answers,
        "result": ai_result,
    }
    _save_log(record)
    ai_result["session_id"] = record["session_id"]
    return jsonify(ai_result)


@app.route("/api/followup", methods=["POST"])
def api_followup():
    body = request.get_json(force=True, silent=True) or {}
    result = generate_followup_evaluation(body, QUESTIONS, DIMENSIONS, PERSONAS)

    record = {
        "session_id": str(uuid.uuid4()),
        "created_at": datetime.datetime.utcnow().isoformat() + "Z",
        "mode": "followup",
        "payload": body,
        "result": result,
    }
    _save_log(record)
    result["session_id"] = record["session_id"]
    return jsonify(result)


@app.route("/admin")
def admin():
    pw = request.args.get("pw", "")
    if pw != CONFIG.get("admin_password", ""):
        abort(403)

    logs_dir = os.path.join(BASE_DIR, "data", "logs")
    records = []
    if os.path.isdir(logs_dir):
        files = sorted(os.listdir(logs_dir), reverse=True)[:50]
        for name in files:
            try:
                with open(os.path.join(logs_dir, name), encoding="utf-8") as f:
                    records.append(json.load(f))
            except Exception:
                continue
    return render_template("admin.html", records=records)


def _save_log(record):
    logs_dir = os.path.join(BASE_DIR, "data", "logs")
    os.makedirs(logs_dir, exist_ok=True)
    path = os.path.join(logs_dir, f"{record['session_id']}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(record, f, ensure_ascii=False, indent=2)


def _public_config():
    """屏蔽敏感字段后的 config（给前端和模板用）。"""
    return {
        "app_name": CONFIG.get("app_name", "SBTI · 人格评判大师版"),
        "enable_dynamic_questions": CONFIG.get("enable_dynamic_questions", True),
        "enable_followup": CONFIG.get("enable_followup", True),
        "enable_easter_egg": CONFIG.get("enable_easter_egg", True),
    }


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=False)
