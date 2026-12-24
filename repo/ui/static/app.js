import {createWorkbench, liveEvents} from "/workbench.js";

const $ = (selector, root = document) => root.querySelector(selector);
const view = $("#view");
const projectPicker = $("#project");
const runPicker = $("#run-picker");
const pages = {
  workbench: "实时迁移工作台",
  overview: "项目总览",
  pipeline: "流水线与审计",
  cases: "测试代码对照",
  highlights: "答辩高光",
  runner: "现场工具",
};
const tiers = {
  PASS_VERIFIED: ["验证通过", "good", "pass"],
  PASS_WEAK_WARNING: ["弱断言警告", "warn", "weak"],
  COMPILE_FAIL: ["编译失败", "bad", "compile"],
  EXEC_MISMATCH: ["运行结果差异", "warn", "mismatch"],
  ENV_OR_CRASH: ["环境异常", "violet", "env"],
  COUNT_MISMATCH: ["意外漏跑", "info", "count"],
  BLOCKED_UNSUPPORTED: ["明确受阻", "", "blocked"],
};
const slotColors = {
  translated: ["已翻译", "pass"],
  blocked: ["骨架受阻", "blocked"],
  unsupported: ["模型判不支持", "env"],
  deferred: ["暂缓待补查", "weak"],
  compile_fail: ["编译失败", "compile"],
};
const glyphs = {
  overview: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  pipeline: '<rect x="3" y="4" width="6" height="6" rx="1"/><rect x="15" y="14" width="6" height="6" rx="1"/><path d="M6 10v5a2 2 0 0 0 2 2h7M12 7h8m-4-3 4 3-4 3"/>',
  code: '<path d="m8 6-6 6 6 6m8-12 6 6-6 6m-2-15-4 18"/>',
  spark: '<path d="M12 2c.7 5.5 3.5 8.3 9 9-5.5.7-8.3 3.5-9 9-.7-5.5-3.5-8.3-9-9 5.5-.7 8.3-3.5 9-9ZM20 2v4m-2-2h4"/>',
  terminal: '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m6 9 4 3-4 3m7 0h5"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>',
  refresh: '<path d="M20 8a8 8 0 1 0 .3 7M20 3v5h-5"/>',
  moon: '<path d="M20.7 14A9 9 0 0 1 10 3.3 9 9 0 1 0 20.7 14Z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"/>',
  database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  check: '<path d="m5 12 4 4L19 6"/><circle cx="12" cy="12" r="10"/>',
  filter: '<path d="M3 5h18l-7 8v6l-4 2v-8Z"/>',
  build: '<path d="M5 3v11a4 4 0 0 0 4 4h10M5 8h9m-3-3 3 3-3 3m4 7 4-4m-4 4 4 4"/>',
  shield: '<path d="M12 22s8-3.5 8-10V5l-8-3-8 3v7c0 6.5 8 10 8 10Z"/><path d="m8 12 3 3 5-6"/>',
  play: '<path d="M7 4l14 8-14 8Z"/>',
  search: '<circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/>',
  layers: '<path d="m12 3 9 5-9 5-9-5Zm-9 9 9 5 9-5m-18 5 9 5 9-5"/>',
  trash: '<path d="M3 6h18M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2m-9 0 1 14a1 1 0 0 0 1 1h6a1 1 0 0 0 1-1l1-14M10 11v6m4-6v6"/>',
};
const icon = name => `<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${glyphs[name] || ""}</svg>`;
function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[char]);
}
const formatter = new Intl.NumberFormat("zh-CN", {maximumFractionDigits: 1});
const num = value => value == null ? "—" : formatter.format(value);
const pct = value => value == null ? "—" : `${(100 * value).toFixed(2).replace(/\.?0+$/, "")}%`;
const fmtTokens = value => {
  if (value == null) return "—";
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(2)}M`;
  if (value >= 10_000) return `${(value / 1_000).toFixed(1)}K`;
  return formatter.format(value);
};
const fmtDuration = sec => {
  if (sec == null) return "—";
  const value = Number(sec);
  if (!Number.isFinite(value)) return "—";
  if (value >= 3600) {
    const h = Math.floor(value / 3600);
    const m = Math.floor((value % 3600) / 60);
    return `${h}h ${m}m`;
  }
  if (value >= 60) {
    const m = Math.floor(value / 60);
    const s = Math.round(value % 60);
    return `${m}m ${s}s`;
  }
  return `${formatter.format(value)}s`;
};
const basename = path => String(path ?? "").split(/[\\/]/).at(-1);
const pname = id => id.split("-").slice(1).join("-").replace(/(^|-)([a-z])/g, (_, start, char) => start + char.toUpperCase());
const badge = (label, tone = "", dot = false) => `<span class="status ${tone}">${dot ? '<i class="status-mark"></i>' : ""}${esc(label)}</span>`;
const empty = (title, text = "") => `<div class="empty"><strong>${esc(title)}</strong>${esc(text)}</div>`;
const heading = (title, text) => `<div class="view-heading"><h1>${esc(title)}</h1><p>${esc(text)}</p></div>`;
function panel(title, description, body, action = "") {
  return `<section class="panel"><div class="panel-head"><div><h2>${esc(title)}</h2>
    ${description ? `<p>${esc(description)}</p>` : ""}</div>${action}</div><div class="panel-body">${body}</div></section>`;
}
function table(headers, rows) {
  if (!rows.length) return empty("暂无记录");
  return `<div class="scroll-x"><table class="table"><thead><tr>${headers.map(h => `<th scope="col">${esc(h)}</th>`).join("")}</tr></thead>
    <tbody>${rows.map(row => `<tr>${row.map(cell => `<td>${cell}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}
const facts = items => `<div class="facts">${items.map(([label, value]) => `<span>${esc(label)} <b>${esc(value)}</b></span>`).join("")}</div>`;

function runBadgeMeta(code) {
  return ({
    passed: ["全量通过", "good"],
    partial_pass: ["实跑全过", "teal"],
    compile_failed: ["编译未过", "bad"],
    precheck_failed: ["预检未过", "bad"],
    running: ["运行中", "info"],
    ran: ["已对账", "warn"],
    partial: ["部分完成", "violet"],
    new: ["未运行", ""],
  })[code] || ["未运行", ""];
}

function diagnosisCard(diag) {
  if (!diag || !Object.keys(diag).length) return "";
  const actionLabels = {
    targeted_retranslate: ["定点重译", "warn"],
    offline_reassemble: ["离线重装配", "info"],
    stop_skeleton_root_cause: ["骨架/声明共因止损", "bad"],
    stop_no_repairable_slot: ["无局部可修槽位", "warn"],
    stop_passed: ["已通过", "good"],
  };
  const [actLabel, actTone] = actionLabels[diag.action] || [diag.action || "未知动作", "info"];
  const rootCauses = (diag.skeleton_root_causes || []).map(item => `<li>
    <b class="mono">${esc(item.symbol || item.kind)}</b>
    <span class="muted">(${esc(item.kind)})</span>
    ${item.affected_slots?.length ? ` · 影响槽位 <code class="mono">${esc(item.affected_slots.join(", "))}</code>` : ""}
  </li>`).join("");
  const retran = (diag.retranslate_slots || []).map(item => `<code class="mono">${esc(item.slot_id || item)}</code>`).join(" ");
  return `<div class="diag-card">
    <div class="diag-meta">
      ${badge(actLabel, actTone, true)}
      ${(diag.responsibilities || []).map(r => badge(r, "violet")).join("")}
      ${diag.should_retranslate ? badge("允许进入下一轮修复", "info") : badge("自动停机防白耗额度", "")}
    </div>
    ${diag.reason ? `<p class="diag-reason">${esc(diag.reason)}</p>` : ""}
    ${rootCauses ? `<ul class="diag-list">${rootCauses}</ul>` : ""}
    ${retran ? `<div class="diag-slots">待定点重译槽位：${retran}</div>` : ""}
  </div>`;
}

function precheckCard(precheck, compact = false) {
  const checks = precheck?.checks || [];
  if (!checks.length) return empty("暂无预检查记录", "可点击「预检查」做 0-Token 依赖与预编译核验。");
  const rows = compact ? checks.filter(c => c.status !== "passed") : checks;
  const list = rows.length ? rows : checks;
  return table(["检查项", "结果", "说明", "建议"], list.map(c => [
    `<b class="mono">${esc(c.name)}</b>`,
    c.status === "passed" ? badge("通过", "good") : badge("失败", "bad"),
    esc(c.reason || "—"),
    esc(c.suggestion || "—"),
  ]));
}

function progressBarSvg(ratio, tone = "good", height = 7) {
  const pctVal = Math.max(0, Math.min(100, Number(ratio) || 0));
  const rx = Math.round(height / 2);
  return `<svg class="bar-svg" viewBox="0 0 100 ${height}" preserveAspectRatio="none" aria-hidden="true">
    <rect x="0" y="0" width="100" height="${height}" rx="${rx}" class="bar-bg"/>
    ${pctVal > 0 ? `<rect x="0" y="0" width="${pctVal}" height="${height}" rx="${rx}" class="bar-fg ${tone}"/>` : ""}
  </svg>`;
}

function stageCostBars(stageMetrics, totalTokens, stepTimings = []) {
  if (!stageMetrics?.length && !stepTimings?.length) return empty("暂无步骤耗时与 Token 记录", "运行后这里会展示各主要步骤耗时（≥5s）与 Token 占比。");
  const timingByKey = Object.fromEntries((stepTimings || []).map(t => [t.stage, t.wall_clock_sec]));
  const wallForBucket = key => ({
    project_materials: timingByKey.prepare,
    "05_skeleton": timingByKey["05_cangjie_skeleton"],
    "07_batch": timingByKey["06_batch_translation"],
    "09_fix": timingByKey.verification,
  })[key];
  const tokSum = Math.max(totalTokens || stageMetrics.reduce((a, b) => a + (b.tokens_used || 0), 0), 1);
  const tones = {project_materials: "info", "05_skeleton": "violet", "07_batch": "pass", "09_fix": "weak", other: "blocked"};
  const rows = stageMetrics?.length
    ? stageMetrics.map(row => {
        const tokPct = Math.round(1000 * (row.tokens_used || 0) / tokSum) / 10;
        const wall = wallForBucket(row.key);
        const width = Math.max(tokPct, 2);
        return `<div class="cost-row">
          <div class="cost-head">
            <strong>${esc(row.label)}</strong>
            <span class="mono muted">${num(row.calls)} 次 · ${esc((row.models || []).join("/") || "—")}</span>
            <span class="mono cost-nums" title="${esc(String(row.tokens_used))} tokens"><b>${esc(fmtTokens(row.tokens_used))}</b> (${tokPct}%)${wall != null ? ` · 墙钟 ${esc(fmtDuration(wall))}` : ""}</span>
          </div>
          <div class="cost-track">${progressBarSvg(width, tones[row.key] || "info", 8)}</div>
        </div>`;
      })
    : stepTimings.map(t => {
        const total = Math.max(stepTimings.reduce((a, b) => a + b.wall_clock_sec, 0), 1);
        const pctVal = Math.round(1000 * t.wall_clock_sec / total) / 10;
        return `<div class="cost-row">
          <div class="cost-head"><strong>${esc(t.label)}</strong><span class="mono cost-nums"><b>${esc(fmtDuration(t.wall_clock_sec))}</b> (${pctVal}%)</span></div>
          <div class="cost-track">${progressBarSvg(Math.max(pctVal, 2), "info", 8)}</div>
        </div>`;
      });
  return `<div class="cost-bars">${rows.join("")}</div>`;
}

const state = {
  projects: [], project: null, runName: null, step: 0, cache: new Map(), sequence: 0,
  caseId: "", tier: "", query: "", highlightTab: "fixed", highlightId: "", boardFilter: "all",
  terminal: [], runLabel: "等待命令", active: null, stream: null,
};

function route() {
  const [page, search] = location.hash.slice(1).split("?", 2);
  return {page: pages[page] ? page : "workbench", params: new URLSearchParams(search)};
}
function theme(value) {
  const dark = value === "dark";
  document.documentElement.dataset.theme = value;
  $("#theme").setAttribute("aria-pressed", dark);
  $("#theme").firstElementChild.innerHTML = icon(dark ? "sun" : "moon");
  $("#theme-label").textContent = dark ? "浅色" : "深色";
  try { localStorage.setItem("cj-console-theme", value); } catch {}
}

async function api(url, options) {
  const response = await fetch(url, options);
  const value = await response.json();
  if (!response.ok) {
    const error = new Error(value.error || `HTTP ${response.status}`);
    error.status = response.status;
    error.data = value;
    throw error;
  }
  return value;
}
function resource(name) {
  const query = state.runName && state.runName !== "new" ? "?run=" + encodeURIComponent(state.runName) : "";
  const key = state.project + "/" + name + query;
  if (!state.cache.has(key)) {
    state.cache.set(key, api("/api/projects/" + key).catch(error => {
      state.cache.delete(key);
      throw error;
    }));
  }
  return state.cache.get(key);
}
let noticeTimer;
function notice(message) {
  $("#notice").hidden = false;
  $("#notice").textContent = message;
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => { $("#notice").hidden = true; }, 3600);
}
function syncDeleteButton() {
  const btn = $("#delete-run");
  if (!btn) return;
  btn.disabled = Boolean(state.active) || !state.project || !state.runName || state.runName === "new";
}
function fillRunPicker(preferred) {
  const project = state.projects.find(row => row.id === state.project);
  const runs = project?.runs || [];
  state.runName = preferred === "new" || runs.includes(preferred) ? preferred : runs.at(-1) || "new";
  runPicker.innerHTML = [...runs.map(name => '<option value="' + esc(name) + '">' + esc(name) + '</option>'),
    '<option value="new">＋ 新建轮次</option>'].join("");
  runPicker.disabled = !project;
  runPicker.value = state.runName;
  syncDeleteButton();
}

function projectOptionLabel(row) {
  const [label] = runBadgeMeta(row.run_badge);
  if (row.has_comparison) return `${row.id} · ${Math.round((row.pass_rate || 0) * 100)}%`;
  if (row.runs.length) return `${row.id} · ${label}`;
  return `${row.id} · 未运行`;
}

async function loadProjects(preferred, runName) {
  const data = await api("/api/projects");
  state.projects = data.projects;
  state.project = data.projects.some(row => row.id === preferred) ? preferred : data.default_project;
  projectPicker.innerHTML = data.projects.map(row =>
    '<option value="' + esc(row.id) + '">' + esc(projectOptionLabel(row)) + '</option>').join("");
  projectPicker.disabled = !state.project;
  projectPicker.value = state.project || "";
  fillRunPicker(runName);
  const passedCount = data.projects.filter(row => row.executed_all_passed).length;
  const ranCount = data.projects.filter(row => row.runs.length > 0).length;
  const summaryText = `共 ${data.projects.length} 个项目 · ${passedCount} 个实跑全过 · ${ranCount} 个有运行留档`;
  if ($("#workspace-state")) $("#workspace-state").textContent = summaryText;
  if ($("#crumb-workspace")) $("#crumb-workspace").textContent = summaryText;
}
async function refresh() {
  state.cache.clear();
  await loadProjects(state.project, state.runName);
  await render();
}
function syncUrlSelection() {
  if (!state.project) return;
  const params = new URLSearchParams();
  params.set("project", state.project);
  if (state.runName && state.runName !== "new") params.set("run", state.runName);
  const hash = location.hash || "#workbench";
  try { history.replaceState(null, "", `/?${params.toString()}${hash}`); } catch {}
}
function selectProject(id) {
  const changed = state.project !== id;
  state.project = id;
  projectPicker.value = id;
  if (changed) fillRunPicker();
  syncUrlSelection();
  state.caseId = state.tier = state.query = state.highlightId = "";
  render();
}

function kpi(label, glyph, value, detail, tone = "", extra = "") {
  return `<section class="panel kpi"><div class="kpi-title"><span>${esc(label)}</span><span class="kpi-icon ${tone}">${icon(glyph)}</span></div>
    <div class="kpi-value">${esc(value)}</div><div class="kpi-detail">${esc(detail)}</div>${extra}</section>`;
}
function distribution(counts) {
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  let x = 0;
  const bars = Object.entries(tiers).map(([key, [label, , tone]]) => {
    const value = counts[key] || 0;
    if (!value || !total) return "";
    const width = value * 600 / total;
    const rect = `<rect class="chart-segment ${tone}" x="${x}" y="8" width="${width}" height="28"><title>${label} ${value}</title></rect>`;
    x += width;
    return rect;
  }).join("");
  const legend = Object.entries(tiers).map(([key, [label, , tone]]) =>
    `<button type="button" class="legend-item ${tone}" data-filter="${key}" title="${key}"><i class="legend-dot"></i><span>${label}</span><strong>${num(counts[key] || 0)}</strong></button>`).join("");
  return `<svg class="distribution-chart" viewBox="0 0 600 47" preserveAspectRatio="none" role="img" aria-label="七档对账分布">
    <defs><clipPath id="dist-clip"><rect y="8" width="600" height="28" rx="5"/></clipPath></defs>
    <rect y="8" width="600" height="28" rx="5" fill="var(--chart-grid)"/><g clip-path="url(#dist-clip)">${bars}</g></svg>
    <div class="distribution-legend">${legend}</div>`;
}
function slotDistribution(slotCounts) {
  const entries = Object.entries(slotCounts || {}).filter(([, v]) => v > 0);
  if (!entries.length) return empty("暂无对账或槽位结果", "启动迁移后这里将展示七档对账与槽位状态分布。");
  const total = entries.reduce((a, [, v]) => a + v, 0);
  let x = 0;
  const bars = entries.map(([key, value]) => {
    const [label, tone] = slotColors[key] || [key, "info"];
    const width = value * 600 / total;
    const rect = `<rect class="chart-segment ${tone}" x="${x}" y="8" width="${width}" height="28"><title>${label} ${value}</title></rect>`;
    x += width;
    return rect;
  }).join("");
  const legend = entries.map(([key, value]) => {
    const [label, tone] = slotColors[key] || [key, "info"];
    return `<div class="legend-item ${tone}"><i class="legend-dot"></i><span>${esc(label)}</span><strong>${num(value)}</strong></div>`;
  }).join("");
  return `<svg class="distribution-chart" viewBox="0 0 600 47" preserveAspectRatio="none" role="img" aria-label="槽位状态分布">
    <defs><clipPath id="slot-clip"><rect y="8" width="600" height="28" rx="5"/></clipPath></defs>
    <rect y="8" width="600" height="28" rx="5" fill="var(--chart-grid)"/><g clip-path="url(#slot-clip)">${bars}</g></svg>
    <div class="distribution-legend">${legend}</div>`;
}

function mutants(mutation) {
  return table(["变异体", "源码位置", "变异规则", "判定", "检出测试"], (mutation.mutants || []).map(item => [
    `<b class="mono">${esc(item.mutant_id)}</b>`, `<span class="mono">${esc(item.file?.replace(/^bus_\d+_/, ""))}:${esc(item.line)}</span>`,
    `<span class="mono">${esc(item.mutation)}</span>`, item.status === "killed" ? badge("已检出", "good") : badge(item.status === "survived" ? "存活" : item.status, "warn"),
    item.detected_by?.length ? item.detected_by.map(name => `<div class="mono">${esc(name)}</div>`).join("") : "—",
  ]));
}

function boardProjects() {
  const list = state.projects;
  switch (state.boardFilter) {
    case "passed": return list.filter(p => p.executed_all_passed);
    case "active": return list.filter(p => p.runs.length > 0 && !p.executed_all_passed);
    case "new": return list.filter(p => p.runs.length === 0);
    default: return list;
  }
}

function showOverview(data) {
  const p = data.project, d = p.distribution;
  const [badgeText, badgeTone] = runBadgeMeta(p.run_badge);
  const models = p.configured_models || {};
  const modelText = [...new Set([models.draft_model, models.skeleton_model, models.translation_model, models.fix_model].filter(Boolean))].join(" / ");
  const dualBar = p.has_comparison
    ? `<div class="dual-progress" title="可迁移通过率 vs 全范围通过率">
        <div class="dp-row"><span>可迁移</span><div class="dp-track">${progressBarSvg((p.pass_rate || 0) * 100, "pass", 6)}</div><b class="mono">${pct(p.pass_rate)}</b></div>
        <div class="dp-row"><span>全范围</span><div class="dp-track">${progressBarSvg((p.full_scope_pass_rate || 0) * 100, "info", 6)}</div><b class="mono">${pct(p.full_scope_pass_rate)}</b></div>
      </div>`
    : "";

  const sc = p.slot_status_counts || {};
  const completedCount = (sc.translated || 0) + (sc.passed || 0) + (sc.fixed || 0);
  const guardKpi = p.mutation_valid != null
    ? kpi("质量护栏 · 变异检出", "shield", pct(p.mutation_score),
        `弱断言 ${num(d.PASS_WEAK_WARNING)} · 漏跑 ${num(d.COUNT_MISMATCH)} · 检出 ${num(p.mutation_killed)}/${num(p.mutation_valid)}`, "amber")
    : kpi("槽位交付与质量护栏", "shield",
        completedCount > 0 ? `${num(completedCount)} 已交付` : (p.cj_total != null ? `${num(p.cj_passed)}/${num(p.cj_total)}` : "—"),
        `受阻 ${num((sc.blocked || 0) + (sc.unsupported || 0))} · 暂缓 ${num(sc.deferred || 0)} · 隔离 ${num(p.isolated_slots || 0)} · 弱断言 ${num(d.PASS_WEAK_WARNING)}`, "amber");

  const boardTabs = [
    ["all", `全部项目 (${state.projects.length})`],
    ["passed", `实跑全过 (${state.projects.filter(x => x.executed_all_passed).length})`],
    ["active", `待修/部分 (${state.projects.filter(x => x.runs.length > 0 && !x.executed_all_passed).length})`],
    ["new", `未运行 (${state.projects.filter(x => x.runs.length === 0).length})`],
  ];
  const cards = boardProjects().map(project => {
    const [bText, bTone] = runBadgeMeta(project.run_badge);
    return `<button class="panel project-card ${project.id === p.id ? "active" : ""}" data-project="${esc(project.id)}">
      <div class="card-top"><h3><small>${esc(project.id.split("-")[0])}</small>${esc(pname(project.id))}</h3>${badge(bText, bTone, true)}</div>
      <div class="card-metrics">
        <span>仓颉实跑 <strong>${project.cj_total != null ? `${num(project.cj_passed)}/${num(project.cj_total)}` : "—"}</strong></span>
        <span>可迁移率 <strong>${pct(project.pass_rate)}</strong></span>
        <span>Token <strong>${fmtTokens(project.total_tokens)}</strong></span>
      </div>
      <p>${num(project.java_files)} Java · ${num(project.cj_files)} 仓颉 · ${project.runs.length ? `${project.runs.length} 轮 (${esc(project.run_name)})` : "尚无运行轮次"}</p>
    </button>`;
  }).join("");

  const alertHtml = data.precheck?.status === "failed"
    ? `<div class="section">${panel("项目预检查未通过", "0 Token 拦截，未进入模型翻译阶段", precheckCard(data.precheck))}</div>`
    : (data.diagnosis?.overall_failed && !p.executed_all_passed
      ? `<div class="section">${panel("最新验证根因诊断（优化 11）", "自动归因编译/运行失败责任环节", diagnosisCard(data.diagnosis))}</div>`
      : "");

  const mutationHtml = p.mutation_valid != null
    ? `<div class="section">${panel("变异检出明细", `${num(p.mutation_killed)} / ${num(p.mutation_valid)} 个有效变异被检出`, mutants(data.mutation))}</div>`
    : `<div class="section"><div class="panel compact-bar"><div><strong>轻量变异检出尚未运行</strong><span class="muted"> · 可在隔离副本中验证生成测试对人工缺陷的检出率（0 Token）</span></div>
        <div class="actions"><a class="button secondary" href="#runner">前往现场工具</a></div></div></div>`;

  const summaryHtml = data.summary
    ? `<div class="section"><section class="panel"><details class="summary-fold"><summary><span>展开完整汇总报告 · results/summary_report.md</span><small class="mono muted">${num(data.summary.length)} 字符</small></summary>
        <div class="panel-body"><pre class="artifact-text">${esc(data.summary)}</pre></div></details></section></div>`
    : "";

  view.innerHTML = `<section class="hero"><div>
      <div class="eyebrow">项目总览 / ${esc(p.id)}</div><h1>${esc(pname(p.id))}</h1>
      <div class="hero-meta">
        <span class="mono">${esc(p.run_name)}</span><i class="dot"></i>
        <span>${num(p.java_files)} 个 Java 文件 · ${num(p.cj_files)} 个仓颉文件</span>
        ${p.code_version ? `<i class="dot"></i><span class="mono">git ${esc(p.code_version)}</span>` : ""}
        ${modelText ? `<i class="dot"></i><span class="mono">${esc(modelText)}</span>` : ""}
        ${badge(badgeText, badgeTone, true)}
      </div></div>
      <div class="actions">
        <a class="button secondary" href="#pipeline">${icon("pipeline")}流水线与审计</a>
        <a class="button secondary" href="#cases">${icon("code")}代码对照</a>
        <a class="button primary" href="#workbench">${icon("terminal")}实时工作台</a>
      </div>
    </section>
    <div class="kpi-grid">
      ${kpi("双口径通过率", "check", pct(p.pass_rate),
        p.has_comparison ? `${num(p.passing_methods)}/${num(p.eligible)} 可迁移 · 全范围 ${num(p.passing_methods)}/${num(p.full_scope_total)} · 排除 ${num(d.BLOCKED_UNSUPPORTED)} 受阻` : "等待运行对账", "green", dualBar)}
      ${kpi("CLI Token 与总耗时", "layers", fmtTokens(p.total_tokens),
        p.agent_calls ? `${num(p.agent_calls)} 次调用 · 墙钟总耗时 ${fmtDuration(p.wall_clock_sec)}` : "暂无模型调用记录", "purple")}
      ${kpi("编译错误收敛", "build",
        p.compile_final_errors == null ? "—" : p.compile_first_errors == null ? `${num(p.compile_final_errors)} 错` : `${num(p.compile_first_errors)} → ${num(p.compile_final_errors)}`,
        p.compile_status === "ok"
          ? `编译通过 · 修复 ${num(p.feedback_fixed)} 槽位 · 差异 ${num(p.target_diffs)} 项`
          : (p.diagnosis_action ? `诊断动作：${p.diagnosis_action}` : "等待编译验证"))}
      ${guardKpi}
    </div>
    ${alertHtml}
    <div class="section dashboard-split">
      ${panel(p.has_comparison ? "七档对账分布" : "槽位交付状态分布",
        p.has_comparison ? "按 Java 测试方法对账 · 点击图例跳转对应代码" : "尚未进入运行对账，先展示翻译与装配槽位分布",
        p.has_comparison ? distribution(d) : slotDistribution(p.slot_status_counts))}
      ${panel("每步耗时与 Token 分布",
        p.total_tokens ? `总计 ${fmtTokens(p.total_tokens)} tokens · 墙钟总耗时 ${fmtDuration(p.wall_clock_sec)}（略过 <5s 步骤）` : "按主要步骤归集真实墙钟耗时与 Token",
        stageCostBars(data.stage_metrics, p.total_tokens, data.step_timings),
        '<a class="link-button" href="#pipeline">明细</a>')}
    </div>
    <section class="section">
      <div class="section-heading">
        <div><h2>跨项目全景看板</h2><p>覆盖全部本地 benchmark 项目 · 点击任意卡片切换上下文</p></div>
        <div class="wb-filters board-filters">${boardTabs.map(([k, lbl]) =>
          `<button type="button" class="wb-chip ${state.boardFilter === k ? "selected" : ""}" data-board-filter="${k}">${esc(lbl)}</button>`).join("")}</div>
      </div>
      <div class="comparisons">${cards || `<div class="panel">${empty("当前筛选下无项目")}</div>`}</div>
    </section>
    ${summaryHtml}
    ${mutationHtml}`;
  if (p.legacy_blocked_reclassified) $(".distribution-legend", view)?.insertAdjacentHTML("afterend",
    `<p class="kpi-detail section">旧版报告的 ${num(p.legacy_blocked_reclassified)} 项已按现有受阻原因归类。</p>`);
}

function listBox(title, records) {
  return `<section class="inner"><h3>${esc(title)} · ${records.length}</h3>${records.length
    ? `<ul class="plain-list">${records.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : '<p class="muted">暂无记录</p>'}</section>`;
}
function charts(batches) {
  if (!batches.length) return empty("暂无 Batch 留档");
  const width = Math.max(540, batches.length * 35 + 46), interval = (width - 58) / batches.length;
  const max = Math.max(...batches.map(row => row.packet_bytes || 0), 1);
  return `<svg class="batch-chart" role="img" aria-label="Batch 包体大小，单位 KiB" viewBox="0 0 ${width} 207">
    ${[0, .5, 1].map(n => { const y = 175 - 145 * n;
      return `<line class="grid" x1="45" y1="${y}" x2="${width - 10}" y2="${y}"/><text x="7" y="${y + 4}">${num(n * max / 1024)}</text>`; }).join("")}
    ${batches.map((row, i) => { const x = 47 + i * interval, h = (row.packet_bytes || 0) * 145 / max;
      return `<rect class="bar ${row.kind === "infra" ? "infra" : ""}" x="${x}" y="${175 - h}" width="${Math.max(8, interval - 9)}" height="${h}" rx="3">
        <title>${esc(row.batch_id)} · ${esc(row.target_file)} · ${num(row.packet_bytes)} B</title></rect><text x="${x}" y="195">${String(i + 1).padStart(2, "0")}</text>`; }).join("")}</svg>`;
}

function stepContents(data, step) {
  const p = data.project, details = step.details || {}, audits = data.audits || {};
  const showFacts = values => facts(values.map(([label, key]) => [label, num(details[key])]));
  switch (step.step) {
    case 0: {
      const symbols = [...(data.symbols.types || []), ...(data.symbols.callables || [])].filter(row => (row.modifiers || []).includes("public"));
      const cand = audits.candidate_audit?.audit_summary || {};
      return facts([
        ["预检查", data.precheck?.status || details.precheck?.status || "未记录"],
        ["候选文件", num(cand.total_candidates ?? audits.candidate_audit?.candidates_total)],
        ["选中测试类", num(p.test_classes)],
        ["辅助文件", num(p.support_files)],
        ["待复核候选", num(cand.pending_review_files?.length ?? 0)],
        ["公开签名", symbols.length],
      ])
        + (data.precheck?.checks?.length ? `<div class="section"><h3>项目预检查明细（优化 01）</h3>${precheckCard(data.precheck)}</div>` : "")
        + `<div class="split-list">${listBox("测试文件", data.selection.selected_test_files || [])}
          ${listBox("辅助文件", data.selection.test_support_files || [])}</div>`
        + `<details class="fold"><summary>查看项目材料中的公开签名 (${symbols.length})</summary>${listBox("真实目标签名", symbols.map(x => `${x.qualified_name} · ${x.signature}`))}</details>`;
    }
    case 1:
      return showFacts([["文件", "files"], ["类", "classes"], ["成员", "members"], ["测试入口", "invocations"]]);
    case 2: {
      const idx = details.static_index || {};
      return facts([
        ["覆盖策略", details.reason || "disabled"],
        ["覆盖请求", num(details.requested)],
        ["覆盖采集", num(details.collected)],
        ["索引文件", num(idx.files)],
        ["索引类型", num(idx.types)],
        ["索引成员", num(idx.members)],
      ]);
    }
    case 3:
      return facts([
        ["材料分片", num(details.shards)],
        ["项目约定条目", num(details.items)],
        ["识别问题", num(details.issues)],
        ["目标签名", num(details.signatures)],
        ["消耗 Token", fmtTokens(details.tokens_used)],
        ["阶段耗时", fmtDuration(details.elapsed_sec)],
      ]) + (data.stage_metrics?.length ? `<div class="section">${stageCostBars(data.stage_metrics.filter(s => s.key === "project_materials"), details.tokens_used, data.step_timings)}</div>` : "");
    case 4: {
      const ma = details.member_audit || {};
      const disp = ma.summary?.disposition_counts || {};
      const warns = ma.warning_samples || [];
      return facts([
        ["骨架状态", step.status],
        ["分片数", num(details.parts_count)],
        ["映射槽位", num(details.slots ?? disp.slot)],
        ["受阻成员", num(details.blocked_count ?? disp.blocked)],
        ["待复核", num(disp.pending_review)],
        ["结构错误", num(details.errors)],
        ["消耗 Token", fmtTokens(details.tokens_used)],
        ["耗时", fmtDuration(details.elapsed_sec)],
      ]) + (warns.length
        ? `<div class="section"><h3>成员审计告警抽样（优化 07 · 前 ${warns.length} 条）</h3>${table(["成员", "角色", "原因"],
            warns.map(w => [`<span class="mono">${esc(w.name || w.source_member_id)}</span>`, badge(w.role || "—", "info"), esc(w.reason || "—")]))}</div>`
        : "");
    }
    case 5:
      return facts([["Batch", num(p.batch_count)], ["装箱槽位", num(p.batch_slots)], ["基建包", data.batches.filter(row => row.kind === "infra").length]])
        + charts(data.batches)
        + table(["批次", "目标文件", "类型", "槽位", "Java 源码行", "字节"], data.batches.map(row => [
          `<span class="mono">${esc(row.batch_id)}</span>`, esc(row.target_file || "—"),
          row.kind === "infra" ? badge("基建", "violet") : badge("测试", "info"), num(row.slot_ids?.length), num(row.source_lines), num(row.packet_bytes)]));
    case 6: {
      const dm = details.delivery_manifest?.summary || {};
      const sl = details.symbol_lookup_audit?.summary || {};
      const lookupCats = Object.entries(sl.by_category || {}).map(([k, v]) => `${k}:${v}`).join(" · ");
      return facts([
        ["总调用", num(p.agent_calls)],
        ["总 Token", fmtTokens(p.total_tokens)],
        ["累计耗时", fmtDuration(p.agent_seconds)],
        ["已有响应", `${num(details.batches_with_response)}/${num(details.batches_total)}`],
        ["共享约定", num(dm.shared_materials)],
        ["按需补查", sl.total_requests ? `${num(sl.total_requests)} 次 (${num(sl.slots_with_requests)} 槽)` : "0"],
      ])
        + (lookupCats ? `<p class="kpi-detail lookup-summary">补查分类（优化 10）：<span class="mono">${esc(lookupCats)}</span></p>` : "")
        + table(["阶段", "输入包 / 批次", "模型", "包体", "Token", "耗时", "状态"], data.metrics.map(row => [
          `<span class="mono">${esc(row.stage)}</span>`,
          `<span class="mono">${esc(row.packet || row.responses?.join("、") || "—")}</span>`,
          `<span class="mono">${esc(row.model || "default")}</span>`,
          `${num(row.packet_bytes)} B`,
          `<span class="mono">${fmtTokens(row.tokens_used)}</span>`,
          fmtDuration(row.elapsed_sec),
          badge(row.status || "—", String(row.status || "").startsWith("ok") ? "good" : "bad"),
        ]));
    }
    case 7: {
      const iso = details.isolated_slots || [];
      return facts([
        ["已发布文件", num((details.published_tests || []).length)],
        ["映射槽位行", num(details.slot_lines)],
        ["装配隔离槽位", num(iso.length)],
      ]) + listBox("已发布测试文件", details.published_tests || [])
        + (iso.length ? `<details class="fold"><summary>查看装配隔离槽位 (${iso.length})</summary>${listBox("隔离清单", iso.map(x => `${x.slot_id} · ${x.file}`))}</details>` : "");
    }
    case 8: {
      const jc = details.java_counts || {};
      return facts([
        ["Java 通过/失败", jc.passed != null ? `${num(jc.passed)} / ${num(jc.failed)}` : "—"],
        ["仓颉编译", details.compile_status || "—"],
        ["编译错误", num(details.compile_errors)],
        ["仓颉发现", num(details.discovered)],
        ["仓颉通过", num(details.passed)],
      ]) + (details.diagnosis?.overall_failed ? `<div class="section">${diagnosisCard(details.diagnosis)}</div>` : "")
        + (p.mutation_valid != null ? `<div class="section">${mutants(data.mutation)}</div>` : "");
    }
    case 9:
      return facts([
        ["修复轮数", num(details.rounds)],
        ["已修复槽位", num(p.feedback_fixed)],
        ["目标行为差异", num(p.target_diffs)],
        ["消耗 Token", fmtTokens(details.tokens_used)],
        ["耗时", fmtDuration(details.elapsed_sec)],
      ]) + (details.diagnosis?.overall_failed ? `<div class="section">${diagnosisCard(details.diagnosis)}</div>` : "")
        + table(["轮次", "编译状态", "报错数", "诊断动作", "失败槽位"],
          data.rounds.map(row => [
            row.round ? `反馈 ${row.round}` : "首轮",
            badge(row.status || "—", row.status === "ok" ? "good" : "bad"),
            num(row.errors),
            `<span class="mono">${esc(row.diagnosis_action || "—")}</span>`,
            esc((row.failed_slots || []).join("、") || "—"),
          ]))
        + '<p class="section"><a href="#highlights" class="link-button">查看单槽位修复 Diff 与业务证据 →</a></p>';
    default: return "";
  }
}

function stepStatusMeta(status, step = null) {
  if (status === "partial") {
    if (step?.key === "08_runtime_validation") return ["实跑全过", "实跑全过（含受阻）", "teal"];
    if (step?.key === "05_cangjie_skeleton") return ["部分放行", "部分放行", "teal"];
    return ["部分完成", "部分完成", "teal"];
  }
  return ({
    done: ["已记录", "已记录", "good"],
    passed: ["已通过", "已通过", "good"],
    incomplete: ["部分完成", "部分完成", "warn"],
    failed: ["未全通过", "未全通过", "bad"],
    running: ["运行中", "运行中", "info"],
    waiting: ["等待交接", "等待交接", "warn"],
    stopped: ["已停止", "已停止", "bad"],
  })[status] || ["暂无记录", "待运行", ""];
}

function showPipeline(data) {
  const active = data.steps[state.step] || data.steps[0];
  const [, activeBadgeLabel, activeTone] = stepStatusMeta(active.status, active);
  view.innerHTML = heading("流水线与审计", "从 Step 0 预检/发现到 Step 9 单槽位反馈 · 覆盖全部审计清单与 Token 消耗")
    + `<div class="step-legend">${badge("0-Token 程序执行", "info", true)}${badge("无状态 Batch SubAgent", "violet", true)}${badge("单槽位反馈", "good", true)}</div>
      <div class="step-strip" aria-label="流程步骤">${data.steps.map(row => {
        const [shortLabel, , tone] = stepStatusMeta(row.status, row);
        return `<button class="step ${row.kind} ${row.status} ${row.step === state.step ? "selected" : ""}" type="button" data-step="${row.step}" aria-pressed="${row.step === state.step}">
        <span class="step-num">STEP ${row.step}</span><b>${esc(row.name)}</b><small class="step-status-text ${tone}">${esc(shortLabel)}</small></button>`;
      }).join("")}</div>
      <div class="section">${panel(`Step ${active.step} · ${active.name}`, active.description, stepContents(data, active), badge(activeBadgeLabel, activeTone))}</div>`;
}

function highlight(line) {
  const syntax = /(\/\/.*$|\/\*.*?(?:\*\/|$)|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|@\w+|\b(?:package|import|class|public|private|protected|static|final|void|func|let|var|new|return|throw|throws|if|else|for|while|in|match|case|try|catch|spawn|true|false|null|None|Some|assert|init|interface|extends)\b|\b\d+(?:\.\d+)?\b|\b[A-Z][a-zA-Z0-9_]*\b)/g;
  let result = "", end = 0;
  for (const match of line.matchAll(syntax)) {
    const token = match[0];
    const tone = token.startsWith("//") || token.startsWith("/*") ? "comment" : /^["']/.test(token) ? "string" :
      /^\d/.test(token) ? "number" : /^[A-Z]/.test(token) && !["Some", "None"].includes(token) ? "type" : "key";
    result += esc(line.slice(end, match.index)) + `<span class="tok-${tone}">${esc(token)}</span>`;
    end = match.index + token.length;
  }
  return result + esc(line.slice(end));
}

function codeCard(title, snippet, missing = "暂无源码片段", emphasize = false) {
  if (!snippet) return `<div class="code-card"><div class="code-title"><strong>${esc(title)}</strong></div>${empty(missing)}</div>`;
  const lines = snippet.text.split("\n").map((line, index) => {
    const n = snippet.start_line + index;
    const marked = emphasize && n >= snippet.highlight_start && n <= snippet.highlight_end;
    return `<div class="code-line${marked ? " marked" : ""}"><span class="number">${n}</span><code>${highlight(line)}</code></div>`;
  }).join("");
  const range = snippet.slot_start_line ? `槽位 ${snippet.slot_start_line}–${snippet.slot_end_line}` : `${snippet.start_line}–${snippet.end_line}`;
  return `<div class="code-card"><div class="code-title"><strong>${esc(title)}</strong>
    <small title="${esc(snippet.file)}">${esc(basename(snippet.file))} · ${esc(range)}</small></div>
    <div class="code-scroll" tabindex="0"><div class="code-lines">${lines}</div></div></div>`;
}

function resultBadge(value) {
  const names = {passed: "通过", failed: "失败", error: "错误", skipped: "跳过", not_found: "未实跑", not_recorded: "未记录"};
  return badge(names[value] || value || "未记录", ({passed: "good", failed: "bad", error: "bad", skipped: "warn"})[value] || "");
}
function caseDetail(row) {
  const output = $("#case-detail");
  if (!row) { output.innerHTML = empty("没有匹配的用例", "可以切换状态或清空搜索词。"); return; }
  const [label, tone] = tiers[row.verdict] || [row.verdict, ""];
  const note = row.target_behavior_diff || row.note;
  output.innerHTML = `<div class="detail-head"><h2>${esc(row.method)}</h2><p class="mono">${esc(row.class_name)}${row.slot_id ? " · " + esc(row.slot_id) : ""}</p>
    <div class="actions">${badge(label, tone, true)}<span class="muted">Java</span>${resultBadge(row.java_status)}
    <span class="muted">仓颉</span>${resultBadge(row.cangjie_status)}</div></div>
    ${note ? `<div class="note-box">${esc(note)}</div>` : ""}
    <div class="code-grid">${codeCard("Java 原始测试", row.java)}${codeCard("仓颉生成测试", row.cangjie,
      row.verdict === "BLOCKED_UNSUPPORTED" ? "源测试明确受阻，未生成仓颉槽位" : "暂无对应发布片段")}</div>`;
}

function updateCaseList(cases) {
  const search = state.query.toLowerCase().trim();
  const matches = cases.filter(row => (!state.tier || state.tier === row.verdict) &&
    (!search || `${row.java_case} ${row.slot_id || ""} ${row.note || ""}`.toLowerCase().includes(search)));
  const groups = new Map();
  for (const row of matches) {
    if (!groups.has(row.class_name)) groups.set(row.class_name, []);
    groups.get(row.class_name).push(row);
  }
  if (!matches.some(row => row.id === state.caseId)) state.caseId = matches[0]?.id || "";
  $("#case-list").innerHTML = `<p class="list-count">${matches.length} / ${cases.length} 条用例</p>`
    + [...groups].map(([name, rows]) => `<div class="list-group" title="${esc(name)}">${esc(name.split(".").at(-1))} · ${rows.length}</div>`
      + rows.map(row => {
        const [label, tone] = tiers[row.verdict] || [row.verdict, ""];
        return `<button class="case-row ${row.id === state.caseId ? "selected" : ""}" type="button" data-case="${esc(row.id)}" aria-pressed="${row.id === state.caseId}">
          <i class="status-mark ${tone}"></i><span><strong>${esc(row.method)}</strong><small>${esc(label)}</small></span></button>`;
      }).join("")).join("");
  caseDetail(matches.find(row => row.id === state.caseId));
}

function showCases(cases) {
  view.innerHTML = heading("测试代码对照", "按类筛选用例，逐项对照 Java 原文、仓颉译文和槽位行号。");
  if (!cases.length) { view.innerHTML += `<div class="panel">${empty("暂无用例对账", "完成编译实跑对账后，这里会展示全量对账代码对照；翻译中可在「实时工作台」查看实时译文。")}</div>`; return; }
  view.innerHTML += `<div class="explorer"><section class="panel"><div class="case-tools">
    <label class="search">${icon("search")}<input type="search" class="field" id="case-query" aria-label="搜索测试方法" placeholder="搜索测试方法、槽位…" value="${esc(state.query)}"></label>
    <select id="case-filter" aria-label="按对账状态筛选"><option value="">全部对账状态</option>
    ${Object.entries(tiers).map(([key, [label]]) => `<option value="${key}"${state.tier === key ? " selected" : ""}>${label}</option>`).join("")}</select>
    </div><div class="list-pane" id="case-list"></div></section><section class="panel detail" id="case-detail"></section></div>`;
  updateCaseList(cases);
  $("#case-query").addEventListener("input", event => { state.query = event.target.value; updateCaseList(cases); });
  $("#case-filter").addEventListener("change", event => { state.tier = event.target.value; updateCaseList(cases); });
  $("#case-list").addEventListener("click", event => {
    const button = event.target.closest("[data-case]");
    if (!button) return;
    state.caseId = button.dataset.case;
    $("#case-list").querySelectorAll("[data-case]").forEach(row => {
      row.classList.toggle("selected", row === button);
      row.setAttribute("aria-pressed", row === button);
    });
    caseDetail(cases.find(row => row.id === state.caseId));
  });
}

function lineDiff(before, after) {
  const left = before.split("\n"), right = after.split("\n");
  if (left.length * right.length > 250000) return [
    ...left.map((line, i) => ["del", i + 1, "", line]), ...right.map((line, i) => ["add", "", i + 1, line])];
  const lengths = Array.from({length: left.length + 1}, () => new Uint16Array(right.length + 1));
  for (let a = left.length - 1; a >= 0; a--) for (let b = right.length - 1; b >= 0; b--) {
    lengths[a][b] = left[a] === right[b] ? lengths[a + 1][b + 1] + 1 : Math.max(lengths[a + 1][b], lengths[a][b + 1]);
  }
  const rows = [];
  let a = 0, b = 0;
  while (a < left.length || b < right.length) {
    if (a < left.length && b < right.length && left[a] === right[b]) {
      rows.push(["same", a + 1, b + 1, left[a]]); a++; b++;
    } else if (a < left.length && (b === right.length || lengths[a + 1][b] >= lengths[a][b + 1])) {
      rows.push(["del", a + 1, "", left[a]]); a++;
    } else {
      rows.push(["add", "", b + 1, right[b]]); b++;
    }
  }
  return rows;
}
function diffCard(item) {
  return `<div class="snippet-stack"><div class="code-card"><div class="code-title"><strong>修复前 / 修复后</strong><small>− 删除行 · + 新增行 · 片段相对行号</small></div>
    <div class="code-scroll" tabindex="0"><table class="diff-table" aria-label="单槽位行级差异"><tbody>
    ${lineDiff(item.before, item.after).map(([kind, a, b, line]) => `<tr class="${kind}"><td class="number">${a}</td><td class="number">${b}</td>
      <td class="sign">${kind === "add" ? "+" : kind === "del" ? "−" : " "}</td><td>${highlight(line)}</td></tr>`).join("")}</tbody></table></div></div></div>`;
}
function showHighlights(data) {
  const fixed = state.highlightTab === "fixed", cases = data[state.highlightTab];
  let item = cases.find(row => row.id === state.highlightId) || cases[0];
  state.highlightId = item?.id || "";
  view.innerHTML = heading("答辩高光", "追溯单槽位编译修复 Diff、反馈诊断与目标库行为差异证据。")
    + `<div class="tabs" role="tablist" aria-label="高光类别">
      <button class="tab" type="button" role="tab" aria-selected="${fixed}" data-hl-tab="fixed">编译报错与修复 Diff · ${data.fixed.length}</button>
      <button class="tab" type="button" role="tab" aria-selected="${!fixed}" data-hl-tab="target_behavior_diff">目标库行为差异 · ${data.target_behavior_diff.length}</button></div>`;
  if (!item) {
    view.innerHTML += `<div class="panel">${empty(fixed ? "本轮暂无已留档的修复 Diff" : "本轮暂无确认的目标行为差异",
      "若首轮即 0 错编译通过，或尚未进入修复轮，则不会产生 Step 9 修复记录。")}</div>`;
    return;
  }
  view.innerHTML += `<div class="highlight-panel"><section class="panel"><div class="highlight-list">
    ${cases.map(row => `<button type="button" class="case-row ${row === item ? "selected" : ""}" aria-pressed="${row === item}" data-hl-id="${esc(row.id)}">
      <i class="status-mark ${fixed ? "good" : "warn"}"></i><span><strong>${esc(row.case?.split("#").at(-1) || row.slot_id)}</strong><small>${esc(row.id)}</small></span></button>`).join("")}
    </div></section><section class="panel detail"><div class="detail-head"><h2>${esc(item.case?.split("#").at(-1) || item.slot_id)}</h2>
      <div class="actions">${badge(`第 ${item.round} 轮`, "info")}${badge(item.trigger || "反馈", fixed ? "good" : "warn")}
      <span class="mono muted">${esc(item.slot_id)}</span><a class="link-button" href="#cases?case=${encodeURIComponent(item.slot_id)}">追溯测试代码</a></div></div>
      ${item.evidence ? `<div class="evidence"><strong>${fixed ? "原始编译诊断" : "实际与预期的运行差异"}</strong><pre>${esc(item.evidence)}</pre></div>` : ""}
      ${item.explanation ? `<div class="note-box">${esc(item.explanation)}</div>` : ""}
      ${fixed ? diffCard(item) : `<div class="snippet-stack">${item.target_sources.length
        ? item.target_sources.map(snippet => codeCard("仓颉业务源码", snippet, "", true)).join("") : empty("说明中没有可解析的目标文件行号")}</div>`}
    </section></div>`;
}

function terminalWrite(line) {
  state.terminal.push(line);
  if (state.terminal.length > 5000) state.terminal.shift();
  const output = $("#terminal-log");
  live.logChanged();
  if (output) {
    output.textContent = state.terminal.join("\n");
    output.scrollTop = output.scrollHeight;
  }
}
function runnerStatus() {
  view.querySelectorAll("[data-command]").forEach(button => { button.disabled = Boolean(state.active); });
  if ($("#run-state")) $("#run-state").textContent = state.runLabel;
  syncDeleteButton();
  live.controlsChanged();
}
function showRunner(data) {
  const commands = [
    ["check", "check", "项目预检查", "检查依赖与双端预编译，不创建正式轮次", "0 Token · 约 5 秒", "good"],
    ["discover", "filter", "测试发现", "扫描 Java 测试与支持文件并输出候选审计", "0 Token · 约 3 秒", "info"],
    ["verify", "build", "现场跑 Verify", "编译已发布仓颉测试并实跑逐例对账", "编译实跑 · 约 5–15 秒", "violet"],
    ["mutate", "shield", "现场跑 Mutate", "在隔离副本中执行轻量变异检出", "0 Token · 约 15 秒", "warn"],
  ];
  view.innerHTML = heading("现场工具", `当前项目 ${data.project.id} (${data.project.run_name}) · 启动后实时接收总控 SSE 输出。`)
    + `<div class="runner-options">${commands.map(([cmd, glyph, title, description, costLabel, tone]) => `<section class="panel run-tile">
      <div class="run-tile-top"><span class="kpi-icon ${tone === "good" ? "green" : tone === "violet" ? "purple" : tone === "warn" ? "amber" : ""}">${icon(glyph)}</span>${badge(costLabel, tone)}</div>
      <h2>${title}</h2><p>${description}</p>
      <button class="button ${cmd === "check" ? "primary" : "secondary"}" type="button" data-command="${cmd}">${icon("play")}运行 ${cmd}</button></section>`).join("")}</div>
      <section class="terminal"><div class="terminal-header"><strong>实时输出</strong><button type="button" id="clear-terminal">清空</button></div>
      <pre class="terminal-log" id="terminal-log" tabindex="0">${esc(state.terminal.join("\n") || "等待启动命令，或在下方查看历史日志。")}</pre>
      <div class="terminal-footer" id="run-state" role="status">${esc(state.runLabel)}</div></section>
      <div class="section">${panel("历史原始日志", "读取当前轮次日志并去除 ANSI 控制字符", data.logs.length ?
        `<div class="log-control"><select id="log-name" aria-label="历史日志">${data.logs.map(row => `<option value="${esc(row.name)}">${esc(row.label)} · ${esc(row.name)}</option>`).join("")}</select>
          <button class="button secondary" id="read-log" type="button">查看日志</button></div><pre id="historical-log" class="artifact-text" hidden></pre>` : empty("暂无历史日志"))}</div>`;
  runnerStatus();
  $("#terminal-log").scrollTop = $("#terminal-log").scrollHeight;
  $("#clear-terminal").onclick = () => { state.terminal = []; $("#terminal-log").textContent = ""; };
  $("#read-log")?.addEventListener("click", async () => {
    const output = $("#historical-log"), name = $("#log-name").value.split("/").map(encodeURIComponent).join("/");
    output.hidden = false;
    output.textContent = "正在读取日志…";
    try {
      const runQuery = state.runName && state.runName !== "new" ? `?run=${encodeURIComponent(state.runName)}` : "";
      const log = await api(`/api/projects/${state.project}/logs/${name}${runQuery}`);
      output.textContent = (log.truncated ? "以下为日志尾段。\n\n" : "") + log.text;
    } catch (error) { output.textContent = error.message; }
  });
}

function connectJob(job) {
  if (state.stream && state.active?.job_id === job.job_id) return;
  state.stream?.close();
  state.active = job;
  state.runLabel = job.project_id + " · " + job.cmd + " 运行中";
  state.activeSince = Date.now() - (job.elapsed_sec || 0) * 1000;
  runnerStatus();
  const stream = new EventSource("/api/jobs/" + job.job_id + "/stream");
  state.stream = stream;
  stream.addEventListener("output", event => terminalWrite(JSON.parse(event.data).line));
  for (const name of liveEvents) {
    stream.addEventListener(name, event => {
      const packet = JSON.parse(event.data);
      live.accept(name, packet, job);
      const text = {
        stage_start: () => `[开始] ${packet.stage}`,
        stage_done: () => `[完成] ${packet.stage}`,
        stage_failed: () => `[${packet.status === "stopped" ? "停止" : "失败"}] ${packet.stage} ${packet.reason || ""}`,
        batch_packed: () => `[装箱] ${packet.batch_id} · ${packet.slot_ids.length} 个槽位 · ${packet.packet_bytes} B`,
        slot_translated: () => `[译文落盘] ${packet.slot_id} → ${packet.path}`,
        slot_blocked: () => `[槽位受阻] ${packet.slot_id} · ${packet.note || ""}`,
        compile_done: () => `[编译] ${packet.status} · ${packet.failed_slots?.length || 0} 个失败槽位`,
        slot_fixed: () => `[反馈] ${packet.slot_id} · R${packet.round || "—"} · ${packet.status}`,
      }[name];
      if (text) terminalWrite(text());
    });
  }
  stream.addEventListener("done", async event => {
    stream.close();
    state.stream = null;
    state.active = null;
    const data = JSON.parse(event.data);
    state.runLabel = (data.stopped ? "已停止" : "退出码 " + data.exit_code) + " · " + num(data.elapsed_sec)
      + " 秒" + (data.handoff_pending ? " · 等待桌面交接" : "");
    terminalWrite("\n" + state.runLabel);
    live.accept("done", data, job);
    runnerStatus();
    try {
      state.cache.clear();
      await loadProjects(state.project, state.runName);
      if (route().page !== "workbench") await render();
    } catch (error) { notice(error.message); }
  });
  stream.onerror = () => {
    if (state.active) { state.runLabel = "连接暂时中断 · 正在重新接收输出"; runnerStatus(); }
  };
}
async function run(cmd, batch = undefined, customRunName = undefined) {
  if (state.active) return;
  state.active = true;
  state.runLabel = "正在启动总控";
  runnerStatus();
  try {
    const payload = {cmd};
    if (cmd !== "check") payload.run_name = state.runName;
    if (batch !== undefined) payload.batch_max_methods = batch;
    if (customRunName) payload.custom_run_name = customRunName;
    const job = await api("/api/projects/" + state.project + "/run", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload),
    });
    state.cache.clear();
    state.terminal = [];
    state.project = job.project_id;
    const project = state.projects.find(item => item.id === job.project_id);
    if (cmd !== "check") {
      if (project && !project.runs.includes(job.run_name)) project.runs.push(job.run_name);
      fillRunPicker(job.run_name);
      syncUrlSelection();
    }
    projectPicker.value = job.project_id;
    connectJob(job);
    if (route().page === "workbench") live.open();
  } catch (error) {
    if (error.status === 409 && error.data.job_id) {
      notice(error.message);
      connectJob(error.data);
    } else {
      state.active = null;
      state.runLabel = "启动失败";
      terminalWrite(error.message);
      notice(error.message);
      runnerStatus();
    }
  }
}
async function stopJob() {
  const job = state.active;
  if (!job?.job_id || job.stopping) return;
  try {
    await api("/api/jobs/" + job.job_id + "/stop", {method: "POST"});
    if (state.active === job) {
      job.stopping = true;
      state.runLabel = "正在停止进程树";
      runnerStatus();
    }
  } catch (error) { notice(error.message); }
}

function blankNewRunData(name, raw) {
  if (name === "cases") return [];
  if (name === "highlights") return {fixed: [], target_behavior_diff: []};
  const base = raw.project || {};
  return {
    ...raw,
    project: {
      ...base,
      run_name: "new (待创建)",
      status: "new",
      run_badge: "new",
      has_comparison: false,
      executed_all_passed: false,
      pass_rate: null,
      full_scope_pass_rate: null,
      full_scope_total: null,
      eligible: null,
      passing_methods: 0,
      java_passed: null,
      java_counts: {},
      cj_passed: null,
      cj_total: null,
      compile_status: null,
      compile_first_errors: null,
      compile_final_errors: null,
      batch_count: null,
      batch_slots: 0,
      total_tokens: null,
      agent_calls: null,
      agent_seconds: null,
      wall_clock_sec: null,
      precheck_status: null,
      precheck_failed: [],
      verification_status: null,
      diagnosis_action: null,
      diagnosis_reason: null,
      slot_status_counts: {},
      isolated_slots: 0,
      feedback_fixed: 0,
      target_diffs: 0,
      mutation_score: null,
      mutation_killed: null,
      mutation_valid: null,
      distribution: Object.fromEntries(Object.keys(tiers).map(k => [k, 0])),
    },
    steps: (raw.steps || []).map(item => ({...item, status: "pending", details: {}})),
    batches: [],
    metrics: [],
    rounds: [],
    selection: {},
    symbols: {},
    mutation: {},
    logs: [],
    summary: "",
    summary_json: {},
    precheck: {},
    diagnosis: {},
    audits: {},
    stage_metrics: [],
    step_timings: [],
    live_progress: {},
  };
}

async function render() {
  const token = ++state.sequence, {page} = route();
  $("#breadcrumb").textContent = pages[page];
  document.body.dataset.page = page;
  document.querySelectorAll("[data-tab-page]").forEach(link => {
    if (link.dataset.tabPage === page) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  document.querySelectorAll("#navigation a").forEach(link => {
    link.title = pages[link.dataset.page];
    if (link.dataset.page === page) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  if (page === "workbench") {
    await live.open();
    return;
  }
  live.close();
  if (!state.project) {
    view.innerHTML = `<div class="panel">${empty("未发现项目配置")}</div>`;
    return;
  }
  const name = page === "cases" || page === "highlights" ? page : "overview";
  const cacheKey = `${state.project}/${name}` + (state.runName && state.runName !== "new" ? `?run=${encodeURIComponent(state.runName)}` : "");
  if (!state.cache.has(cacheKey)) view.innerHTML = `<div class="panel empty">读取${pages[page]}…</div>`;
  try {
    const raw = await resource(name);
    const data = state.runName === "new" ? blankNewRunData(name, raw) : raw;
    if (token === state.sequence) ({overview: showOverview, pipeline: showPipeline, cases: showCases, highlights: showHighlights, runner: showRunner})[page](data);
  } catch (error) {
    if (token === state.sequence) view.innerHTML = `<div class="panel">${empty("读取出错", error.message)}</div>`;
  }
}

view.addEventListener("click", event => {
  const button = event.target.closest("button");
  if (!button) return;
  const data = button.dataset;
  if (data.project) selectProject(data.project);
  if (data.filter) location.hash = `cases?status=${data.filter}`;
  if (data.step != null) { state.step = Number(data.step); render(); }
  if (data.hlTab) { state.highlightTab = data.hlTab; state.highlightId = ""; render(); }
  if (data.hlId) { state.highlightId = data.hlId; render(); }
  if (data.boardFilter) { state.boardFilter = data.boardFilter; render(); }
  if (data.command) run(data.command);
});
function syncRoute() {
  const {page, params} = route();
  if (page === "cases") {
    state.tier = params.get("status") || "";
    state.caseId = params.get("case") || "";
    state.query = "";
  }
}
window.addEventListener("hashchange", () => { syncRoute(); window.scrollTo({top: 0, behavior: "instant"}); render(); });
const live = createWorkbench({
  view, state, api, esc, icon, badge, codeCard, diffCard, resultBadge, empty,
  notice, run, stopJob, connectJob, fmtTokens, fmtDuration, pct, num, runBadgeMeta, diagnosisCard, precheckCard,
});
projectPicker.addEventListener("change", event => selectProject(event.target.value));
runPicker.addEventListener("change", event => {
  state.runName = event.target.value;
  if (state.runName === "new" && !state.active) {
    state.terminal = [];
    state.runLabel = "待启动新轮次";
  }
  syncDeleteButton();
  syncUrlSelection();
  state.caseId = state.tier = state.query = state.highlightId = "";
  render();
});
$("#delete-run").addEventListener("click", async () => {
  if (state.active || !state.project || !state.runName || state.runName === "new") return;
  const targetProject = state.project, targetRun = state.runName;
  if (!window.confirm(`确定删除 ${targetProject} / ${targetRun} 吗？\n\n该轮产物将移入 runs/.trash/ 回收站，界面不再显示。`)) return;
  try {
    await api(`/api/projects/${encodeURIComponent(targetProject)}/runs/${encodeURIComponent(targetRun)}/delete`, {method: "POST"});
    state.cache.clear();
    await loadProjects(targetProject);
    syncUrlSelection();
    await render();
    notice(`已将 ${targetProject} / ${targetRun} 移入回收站`);
  } catch (error) {
    notice(error.message);
  }
});
$("#refresh").addEventListener("click", () => refresh().then(() => notice("已刷新本地运行产物")).catch(error => notice(error.message)));
$("#theme").addEventListener("click", () => theme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
document.querySelectorAll("[data-icon]").forEach(node => { node.innerHTML = icon(node.dataset.icon); });
let initialTheme = "light";
try { initialTheme = localStorage.getItem("cj-console-theme") === "dark" ? "dark" : "light"; } catch {}
theme(initialTheme);
syncRoute();
const selected = new URLSearchParams(location.search);
const hashParams = route().params;
loadProjects(selected.get("project") || hashParams.get("project"), selected.get("run") || hashParams.get("run")).then(render).catch(error => {
  view.innerHTML = `<div class="panel">${empty("无法连接本地项目服务", error.message)}</div>`;
});
