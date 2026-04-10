/* 结果 JSON → DOM 渲染 */
(function () {
  function escapeHtml(s) {
    if (s == null) return "";
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function renderBaseline(baseline) {
    if (!baseline) return "";
    const name = escapeHtml(baseline.cn_name || baseline.type_code || "未命名");
    const sim = baseline.similarity != null ? `${baseline.similarity}%` : "--";
    return `
      <div class="baseline-line-wrap">
        <div class="baseline-line">
          原版会判你为 <strong>${name}</strong> · 相似度 ${sim}
        </div>
      </div>
    `;
  }

  function renderEasterEgg(egg) {
    if (!egg) return "";
    return `
      <div class="easter-banner">
        <div class="egg-name">🎲 隐藏人格触发</div>
        <h3 style="margin:6px 0 10px;font-size:22px;">${escapeHtml(egg.name || "未命名彩蛋")}</h3>
        <p class="egg-desc">${escapeHtml(egg.desc || "")}</p>
      </div>
    `;
  }

  function renderContradictions(list) {
    if (!Array.isArray(list) || list.length === 0) return "";
    const cards = list
      .map((c) => {
        const dims = (c.dims || [])
          .map((d) => `<span class="dim-chip">${escapeHtml(d)}</span>`)
          .join("");
        const missed = c.original_missed
          ? `<p class="missed">原版会错过：${escapeHtml(c.original_missed)}</p>`
          : "";
        return `
          <div class="contradiction-card">
            <div class="card-dims">${dims}</div>
            <h4>${escapeHtml(c.label || "")}</h4>
            <p>${escapeHtml(c.explanation || "")}</p>
            ${missed}
          </div>
        `;
      })
      .join("");
    return `
      <div class="contradictions-title">关键矛盾</div>
      ${cards}
    `;
  }

  function renderDriving(drivingForce, contextShifts) {
    const parts = [];
    if (drivingForce) {
      parts.push(`
        <div class="driving-title">驱动力</div>
        <div class="driving-block">${escapeHtml(drivingForce)}</div>
      `);
    }
    if (contextShifts) {
      parts.push(`
        <div class="driving-title">情境漂移</div>
        <div class="driving-block">${escapeHtml(contextShifts)}</div>
      `);
    }
    return parts.join("");
  }

  function renderSteps(steps) {
    if (!Array.isArray(steps) || steps.length === 0) return "";
    const cards = steps
      .map(
        (s) => `
        <div class="step-card">
          <div class="step-title">${escapeHtml(s.title || "")}</div>
          <div class="step-detail">${escapeHtml(s.detail || "")}</div>
        </div>`
      )
      .join("");
    return `
      <div class="steps-title">我的下一步</div>
      <div class="steps-grid">${cards}</div>
    `;
  }

  function render(data) {
    if (!data || !data.ai_evaluation) {
      return `<div class="card"><p>评判数据缺失。</p></div>`;
    }
    const ai = data.ai_evaluation;
    const baseline = data.original_baseline;

    const parts = [];
    parts.push(renderBaseline(baseline));
    parts.push(renderEasterEgg(ai.easter_egg));

    parts.push(`<h2 class="result-headline">${escapeHtml(ai.headline || "无标题")}</h2>`);

    if (ai.core_insight) {
      parts.push(`<div class="result-insight">${escapeHtml(ai.core_insight)}</div>`);
    }

    parts.push(renderContradictions(ai.contradictions));
    parts.push(renderDriving(ai.driving_force, ai.context_shifts));
    parts.push(renderSteps(data.next_steps));

    return parts.join("");
  }

  window.SBTIRender = { render };
})();
