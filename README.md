# SBTI · 人格评判大师版

> **题目是认真的，评判换成了 AI 人格评判大师。**

这是对 [@蛆肉儿串儿](https://space.bilibili.com/) 的 [UnluckyNinja/SBTI-test](https://github.com/UnluckyNinja/SBTI-test) 的一次重构实验。原版 SBTI 的论点是"题目认真、评判糊弄"——30 道题覆盖 15 个维度认真打分，但评判层用曼哈顿距离把用户向量贴到 25 个预设标签之一。

本版**保留题目**、**替换评判层**：

- 15 维打分和原版完全一致（作为 baseline）
- 评判层换成**人格评判大师** —— 一个注入了心理学 / 人格分析 skills 的 AI Agent
- 输出从"贴一个标签"变成**结构化深度解读**：主要矛盾、驱动力、情境漂移、我的下一步
- 新增玩法：**AI 动态出题**、**AI 反向追问**、**隐藏人格彩蛋**

## 致敬

原作者 [@蛆肉儿串儿](https://space.bilibili.com/) 把这个测试做出来是为了劝戒酒的玩梗产品。本版是对同一份数据的另一种评判角度实验，不是说原版"不好"——只是**评判维度不同**。

原版 repo：<https://github.com/UnluckyNinja/SBTI-test>

## 仅供娱乐

- 本测试**不是**心理诊断工具，**不能**用于医学评估
- 所有解读仅供娱乐参考，不应该成为任何严肃决策的依据
- 不商用，不接入支付

---

## 部署：RunJobs App Container（推荐）

这个项目的技术栈（Flask + OpenAI SDK + 环境变量注入）和我的[智能客服项目](../02-同事skill-AI同事/素材/智能客服设计/)完全一致——可以复用同一套 RunJobs 部署流程。

### 步骤

1. Fork 本仓库到你自己的 GitHub 账号
2. 编辑 [init.sh](./init.sh)，把 `REPO_URL` 改成你自己的 Fork 地址
3. 在 [RunJobs](https://runjobs.ai) 创建一个 App Container 会话
4. 把 [init.sh](./init.sh) 的内容贴进 Init Script
5. 运行会话，等待 `RunJobs` 自动拉取代码、安装依赖、启动服务、暴露端口
6. 打开拿到的公网 URL 即可体验

**不需要**你手动配置 `OPENAI_API_KEY` 或 `OPENAI_BASE_URL` —— RunJobs App Container 会自动注入这两个环境变量。

## 本地跑

```bash
pip install -r requirements.txt
export OPENAI_API_KEY=sk-...
export OPENAI_BASE_URL=https://api.openai.com/v1
export MODEL_NAME=gpt-4o-mini  # 可选
python app.py
```

浏览器打开 `http://localhost:8080`。

## 项目结构

```
sbti-rebuilt/
├── app.py                ← Flask 入口 + 所有路由
├── scoring.py            ← 15 维打分 + 原版曼哈顿距离算法（baseline）
├── evaluator.py          ← AI 评判核心（加载 agents/ 拼 system prompt）
├── question_generator.py ← AI 动态题目生成
├── followup.py           ← AI 反向追问重跑
├── easter_egg.py         ← 彩蛋触发判定
├── config.json           ← 应用配置（开关位）
├── requirements.txt      ← flask + openai
├── init.sh               ← RunJobs App Container 启动脚本
│
├── agents/               ← 人格评判大师的"灵魂"资产
│   ├── SOUL.md           ← 身份和哲学
│   ├── IDENTITY.md       ← 职责、边界、输出纪律
│   └── SKILLS/
│       ├── 01-心理学基础.md
│       ├── 02-矛盾维度识别.md
│       ├── 03-追问设计.md
│       └── 04-隐藏人格检测.md
│
├── templates/            ← Flask 模板
│   ├── index.html        ← 答题 + 结果单页
│   └── admin.html        ← 历史记录查看
│
├── static/
│   ├── style.css         ← 正常主题 + 彩蛋暗色主题
│   ├── app.js            ← 答题状态机
│   └── render.js         ← JSON → DOM 渲染
│
└── data/
    ├── questions.json    ← 30 题（从原版 index.html 剥离）
    ├── dimensions.json   ← 15 维元数据 + L/M/H 解读
    ├── personas.json     ← 25 人格 + HHHH 兜底
    └── logs/             ← 评判历史（运行时生成）
```

## API

- `GET /api/questions?mode=standard|dynamic` — 获取题目
- `POST /api/evaluate` — 提交答案，返回评判 JSON
- `POST /api/followup` — 提交追问答案，返回最终评判 JSON
- `GET /admin?pw=xxx` — 查看历史记录（口令来自 config.json）

## 设计理念

原版的评判层是：

```python
# 原版伪代码
for persona in all_personas:
    distance = sum(abs(user_vec[i] - persona_vec[i]) for i in range(15))
best = min(personas, key=lambda p: distance(user, p))
```

这个算法的问题不是算得不对，而是**把一个人拍扁成了 15 个独立的数字**——完全看不到维度之间的**张力**。

人格评判大师的核心工作是识别这些张力：

- **E2 高 + E1 低** = "高投入 + 高警觉" 型依恋，不是"情感中间值"
- **S 三高 + E/A/So 三低** = "自我强大 + 情感封闭"，不是"平衡型"
- **Ac1 高 + Ac3 低** = "目标太大导致启动恐惧"，不是"动机中等"

具体的矛盾卡片库见 [agents/SKILLS/02-矛盾维度识别.md](./agents/SKILLS/02-矛盾维度识别.md)。

---

## License

代码：MIT
原版题目和 25 人格的版权归 [@蛆肉儿串儿](https://space.bilibili.com/) 所有。
