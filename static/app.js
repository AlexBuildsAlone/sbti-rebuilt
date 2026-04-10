/* 答题状态机 */
(function () {
  const state = {
    mode: "standard",
    questions: [],
    answers: {},
    idx: 0,
    lastResult: null,
    followupQuestions: [],
    followupAnswers: {},
  };

  const screens = {
    start: document.getElementById("start-screen"),
    quiz: document.getElementById("quiz-screen"),
    loading: document.getElementById("loading-screen"),
    followup: document.getElementById("followup-screen"),
    result: document.getElementById("result-screen"),
  };

  function showScreen(name) {
    Object.values(screens).forEach((s) => s.classList.remove("is-active"));
    screens[name].classList.add("is-active");
    document.getElementById("app-root").dataset.mode = name;
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function loadQuestions(mode) {
    const loadingText = document.getElementById("loading-text");
    loadingText.textContent = mode === "dynamic"
      ? "人格评判大师正在现场出题..."
      : "加载题目中...";
    showScreen("loading");
    const resp = await fetch(`/api/questions?mode=${mode}`);
    const data = await resp.json();
    state.mode = data.mode || mode;
    state.questions = data.questions || [];
    state.answers = {};
    state.idx = 0;
  }

  function renderQuestion() {
    const q = state.questions[state.idx];
    if (!q) return;
    const container = document.getElementById("question-container");
    const selected = state.answers[q.id];
    const optsHtml = q.options
      .map(
        (opt, i) => `
        <label class="option-item ${selected === opt.value ? "is-selected" : ""}" data-value="${opt.value}">
          <input type="radio" name="q_${q.id}" value="${opt.value}" ${selected === opt.value ? "checked" : ""} />
          ${escapeHtml(opt.label)}
        </label>`
      )
      .join("");

    container.innerHTML = `
      <div class="question-box">
        <div class="question-dim">${escapeHtml(q.dim)}</div>
        <p class="question-text">${escapeHtml(q.text)}</p>
        <div class="option-list">${optsHtml}</div>
      </div>
    `;

    container.querySelectorAll(".option-item").forEach((el) => {
      el.addEventListener("click", () => {
        const v = parseInt(el.dataset.value, 10);
        state.answers[q.id] = v;
        container.querySelectorAll(".option-item").forEach((e) => e.classList.remove("is-selected"));
        el.classList.add("is-selected");
        document.getElementById("next-btn").disabled = false;
      });
    });

    document.getElementById("progress-idx").textContent = state.idx + 1;
    document.getElementById("progress-total").textContent = state.questions.length;
    document.getElementById("progress-fill").style.width =
      `${((state.idx + 1) / state.questions.length) * 100}%`;

    document.getElementById("prev-btn").disabled = state.idx === 0;
    document.getElementById("next-btn").disabled = state.answers[q.id] === undefined;
    document.getElementById("next-btn").textContent =
      state.idx === state.questions.length - 1 ? "提交评判" : "下一题";
  }

  async function submitAnswers() {
    showScreen("loading");
    document.getElementById("loading-text").textContent =
      "人格评判大师正在解读你的答案...";

    const body = { answers: state.answers };
    // 动态模式下把题目一起传回后端，便于打分
    if (state.mode === "dynamic") body.questions = state.questions;

    try {
      const resp = await fetch("/api/evaluate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await resp.json();
      state.lastResult = data;

      const followups = data.followup_questions || [];
      if (followups.length > 0) {
        state.followupQuestions = followups;
        state.followupAnswers = {};
        renderFollowup();
        showScreen("followup");
      } else {
        renderResult(data);
      }
    } catch (e) {
      alert("评判失败，请稍后再试：" + e.message);
      showScreen("start");
    }
  }

  function renderFollowup() {
    const container = document.getElementById("followup-container");
    container.innerHTML = state.followupQuestions
      .map((q, idx) => {
        const opts = q.options
          .map(
            (opt) => `
            <label class="option-item" data-qid="${q.id}" data-value="${opt.value}">
              <input type="radio" name="f_${q.id}" value="${opt.value}" />
              ${escapeHtml(opt.label)}
            </label>`
          )
          .join("");
        return `
          <div class="question-box">
            <div class="question-dim">追问 ${idx + 1} · ${escapeHtml(q.dim)}</div>
            <p class="question-text">${escapeHtml(q.text)}</p>
            <div class="option-list">${opts}</div>
          </div>`;
      })
      .join("");

    container.querySelectorAll(".option-item").forEach((el) => {
      el.addEventListener("click", () => {
        const qid = el.dataset.qid;
        const v = parseInt(el.dataset.value, 10);
        state.followupAnswers[qid] = v;
        container
          .querySelectorAll(`.option-item[data-qid="${qid}"]`)
          .forEach((e) => e.classList.remove("is-selected"));
        el.classList.add("is-selected");
      });
    });
  }

  async function submitFollowup() {
    if (Object.keys(state.followupAnswers).length < state.followupQuestions.length) {
      alert("请回答所有追问题");
      return;
    }
    showScreen("loading");
    document.getElementById("loading-text").textContent =
      "人格评判大师正在重新定调...";
    try {
      const resp = await fetch("/api/followup", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          original_answers: state.answers,
          followup_answers: state.followupAnswers,
          followup_questions: state.followupQuestions,
        }),
      });
      const data = await resp.json();
      state.lastResult = data;
      renderResult(data);
    } catch (e) {
      alert("追问评判失败：" + e.message);
      showScreen("start");
    }
  }

  function renderResult(data) {
    const container = document.getElementById("result-container");
    container.innerHTML = window.SBTIRender.render(data);

    // 彩蛋主题切换
    const theme = data?.ai_evaluation?.easter_egg?.theme;
    if (theme === "dark") {
      document.body.classList.add("theme-dark");
    } else {
      document.body.classList.remove("theme-dark");
    }
    showScreen("result");
  }

  function escapeHtml(s) {
    if (s == null) return "";
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  // 事件绑定
  document.addEventListener("DOMContentLoaded", () => {
    showScreen("start");

    document.getElementById("mode-switch").addEventListener("click", (e) => {
      const btn = e.target.closest(".mode-btn");
      if (!btn) return;
      document.querySelectorAll(".mode-btn").forEach((b) => b.classList.remove("is-active"));
      btn.classList.add("is-active");
      state.mode = btn.dataset.mode;
    });

    document.getElementById("start-btn").addEventListener("click", async () => {
      await loadQuestions(state.mode);
      showScreen("quiz");
      renderQuestion();
    });

    document.getElementById("prev-btn").addEventListener("click", () => {
      if (state.idx > 0) {
        state.idx -= 1;
        renderQuestion();
      }
    });

    document.getElementById("next-btn").addEventListener("click", () => {
      if (state.idx < state.questions.length - 1) {
        state.idx += 1;
        renderQuestion();
      } else {
        submitAnswers();
      }
    });

    document.getElementById("followup-submit").addEventListener("click", submitFollowup);

    document.getElementById("restart-btn").addEventListener("click", () => {
      document.body.classList.remove("theme-dark");
      state.answers = {};
      state.idx = 0;
      state.followupQuestions = [];
      state.followupAnswers = {};
      showScreen("start");
    });
  });
})();
