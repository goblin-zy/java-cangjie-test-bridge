import {createWorkbench, liveEvents} from "/workbench.js";

const $ = (selector, root = document) => root.querySelector(selector);
const view = $("#view");
const projectPicker = $("#project");
const runPicker = $("#run-picker");
const pages = {workbench:"实时迁移工作台", overview:"总览仪表盘", pipeline:"流水线与降耗", cases:"测试代码对照", highlights:"答辩高光", runner:"现场实跑"};
const tiers = {
  PASS_VERIFIED:["验证通过","good","pass"], PASS_WEAK_WARNING:["弱断言警告","warn","weak"],
  COMPILE_FAIL:["编译失败","bad","compile"], EXEC_MISMATCH:["运行结果差异","warn","mismatch"],
  ENV_OR_CRASH:["环境异常","violet","env"], COUNT_MISMATCH:["意外漏跑","info","count"],
  BLOCKED_UNSUPPORTED:["明确受阻","","blocked"],
};
const glyphs = {
  overview:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  pipeline:'<rect x="3" y="4" width="6" height="6" rx="1"/><rect x="15" y="14" width="6" height="6" rx="1"/><path d="M6 10v5a2 2 0 0 0 2 2h7M12 7h8m-4-3 4 3-4 3"/>',
  code:'<path d="m8 6-6 6 6 6m8-12 6 6-6 6m-2-15-4 18"/>',
  spark:'<path d="M12 2c.7 5.5 3.5 8.3 9 9-5.5.7-8.3 3.5-9 9-.7-5.5-3.5-8.3-9-9 5.5-.7 8.3-3.5 9-9ZM20 2v4m-2-2h4"/>',
  terminal:'<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m6 9 4 3-4 3m7 0h5"/>',
  folder:'<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>',
  refresh:'<path d="M20 8a8 8 0 1 0 .3 7M20 3v5h-5"/>',
  moon:'<path d="M20.7 14A9 9 0 0 1 10 3.3 9 9 0 1 0 20.7 14Z"/>',
  sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"/>',
  database:'<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  check:'<path d="m5 12 4 4L19 6"/><circle cx="12" cy="12" r="10"/>',
  filter:'<path d="M3 5h18l-7 8v6l-4 2v-8Z"/>',
  build:'<path d="M5 3v11a4 4 0 0 0 4 4h10M5 8h9m-3-3 3 3-3 3m4 7 4-4m-4 4 4 4"/>',
  shield:'<path d="M12 22s8-3.5 8-10V5l-8-3-8 3v7c0 6.5 8 10 8 10Z"/><path d="m8 12 3 3 5-6"/>',
  play:'<path d="M7 4l14 8-14 8Z"/>',
  search:'<circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/>',
  layers:'<path d="m12 3 9 5-9 5-9-5Zm-9 9 9 5 9-5m-18 5 9 5 9-5"/>',
};
const icon = name => `<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${glyphs[name] || ""}</svg>`;
function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[char]);
}
const formatter = new Intl.NumberFormat("zh-CN", {maximumFractionDigits:1});
const num = value => value == null ? "—" : formatter.format(value);
const pct = value => value == null ? "—" : `${(100 * value).toFixed(2).replace(/\.?0+$/, "")}%`;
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
const facts = items => `<div class="facts">${items.map(([label,value]) => `<span>${esc(label)} <b>${esc(value)}</b></span>`).join("")}</div>`;
const state = {projects:[], project:null, runName:null, step:0, cache:new Map(), sequence:0,
  caseId:"", tier:"", query:"", highlightTab:"fixed", highlightId:"",
  terminal:[], runLabel:"等待命令", active:null, stream:null};

function route() {
  const [page, search] = location.hash.slice(1).split("?",2);
  return {page:pages[page] ? page : "workbench", params:new URLSearchParams(search)};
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
function fillRunPicker(preferred) {
  const project = state.projects.find(row => row.id === state.project);
  const runs = project?.runs || [];
  state.runName = preferred === "new" || runs.includes(preferred) ? preferred : runs.at(-1) || "new";
  runPicker.innerHTML = [...runs.map(name => '<option value="' + esc(name) + '">' + esc(name) + '</option>'),
    '<option value="new">＋ 新建轮次</option>'].join("");
  runPicker.disabled = !project;
  runPicker.value = state.runName;
}

async function loadProjects(preferred, runName) {
  const data = await api("/api/projects");
  state.projects = data.projects;
  state.project = data.projects.some(row => row.id === preferred) ? preferred : data.default_project;
  projectPicker.innerHTML = data.projects.map(row =>
    '<option value="' + esc(row.id) + '">' + esc(row.id) + (row.runs.length ? ' · ' + row.runs.length + ' 轮' : ' · 未运行') + '</option>').join("");
  projectPicker.disabled = !state.project;
  projectPicker.value = state.project || "";
  fillRunPicker(runName);
  $("#workspace-state").textContent = data.projects.filter(row => row.status === "ran").length + " 个项目已完成对账";
}
async function refresh() {
  state.cache.clear();
  await loadProjects(state.project, state.runName);
  await render();
}
function selectProject(id) {
  const changed = state.project !== id;
  state.project = id;
  projectPicker.value = id;
  if (changed) fillRunPicker();
  state.caseId = state.tier = state.query = state.highlightId = "";
  render();
}

function kpi(label, glyph, value, detail, tone = "") {
  return `<section class="panel kpi"><div class="kpi-title"><span>${esc(label)}</span><span class="kpi-icon ${tone}">${icon(glyph)}</span></div>
    <div class="kpi-value">${esc(value)}</div><div class="kpi-detail">${esc(detail)}</div></section>`;
}
function distribution(counts) {
  const total = Object.values(counts).reduce((a,b) => a+b,0);
  let x = 0;
  const bars = Object.entries(tiers).map(([key,[label,,tone]]) => {
    const value = counts[key] || 0;
    if (!value || !total) return "";
    const width = value * 600 / total;
    const rect = `<rect class="chart-segment ${tone}" x="${x}" y="8" width="${width}" height="28"><title>${label} ${value}</title></rect>`;
    x += width;
    return rect;
  }).join("");
  const legend = Object.entries(tiers).map(([key,[label,,tone]]) =>
    `<button type="button" class="legend-item ${tone}" data-filter="${key}" title="${key}"><i class="legend-dot"></i><span>${label}</span><strong>${num(counts[key] || 0)}</strong></button>`).join("");
  return `<svg class="distribution-chart" viewBox="0 0 600 47" preserveAspectRatio="none" role="img" aria-label="七档对账分布">
    <defs><clipPath id="dist-clip"><rect y="8" width="600" height="28" rx="5"/></clipPath></defs>
    <rect y="8" width="600" height="28" rx="5" fill="var(--chart-grid)"/><g clip-path="url(#dist-clip)">${bars}</g></svg>
    <div class="distribution-legend">${legend}</div>`;
}
function mutants(mutation) {
  return table(["变异体","源码位置","变异规则","判定","检出测试"], (mutation.mutants || []).map(item => [
    `<b class="mono">${esc(item.mutant_id)}</b>`, `<span class="mono">${esc(item.file?.replace(/^bus_\d+_/, ""))}:${esc(item.line)}</span>`,
    `<span class="mono">${esc(item.mutation)}</span>`, item.status === "killed" ? badge("已检出","good") : badge(item.status === "survived" ? "存活" : item.status,"warn"),
    item.detected_by?.length ? item.detected_by.map(name => `<div class="mono">${esc(name)}</div>`).join("") : "—",
  ]));
}
function showOverview(data) {
  const p = data.project, d = p.distribution;
  const runPath = [
    ["filter","Java 基准",p.java_passed == null ? "待运行" : `${num(p.java_passed)} 项通过`],
    ["layers","片段翻译",p.batch_count == null ? "待运行" : `${num(p.batch_count)} 个 Batch`],
    ["code","仓颉实跑",p.cj_total == null ? "待运行" : `${num(p.cj_passed)} / ${num(p.cj_total)} 项通过`],
    ["shield","反馈与变异",p.mutation_score == null ? "待运行" : `${num(p.target_diffs)} 项行为差异 · ${pct(p.mutation_score)} 检出`],
  ];
  const comparisons = state.projects.filter(project => project.has_comparison).map(project =>
    `<button class="panel project-card ${project.id === p.id ? "active" : ""}" data-project="${esc(project.id)}">
      <h3><small>${esc(project.id.split("-")[0])}</small>${esc(pname(project.id))}</h3>
      <div class="card-metrics"><span>Java <strong>${num(project.java_passed)}</strong></span>
      <span>仓颉 <strong>${num(project.cj_passed)} / ${num(project.cj_total)}</strong></span><span>通过率 <strong>${pct(project.pass_rate)}</strong></span></div>
      <p>${num(project.java_files)} 个 Java 文件 · ${num(project.cj_files)} 个仓颉文件 · ${num(project.distribution.BLOCKED_UNSUPPORTED)} 项受阻</p>
    </button>`).join("");
  view.innerHTML = `<section class="hero"><div><div class="eyebrow">运行总览 / ${esc(p.id)}</div><h1>${esc(pname(p.id))}</h1>
      <div class="hero-meta"><span class="mono">${esc(p.run_name)}</span><i class="dot"></i><span>${num(p.java_files)} 个 Java 文件 · ${num(p.cj_files)} 个仓颉文件</span>
      ${p.compile_status === "ok" ? badge("编译通过","good",true) : p.compile_status ? badge("编译异常","bad",true) : badge("等待运行")}</div></div>
      <div class="actions"><a class="button secondary" href="#cases">${icon("code")}代码对照</a><a class="button primary" href="#runner">${icon("play")}现场实跑</a></div>
    </section>
    <div class="kpi-grid">
      ${kpi("可迁移通过率","check",pct(p.pass_rate),p.has_comparison ? `${num(p.passing_methods)} / ${num(p.eligible)} 个方法 · 排除 ${num(d.BLOCKED_UNSUPPORTED)} 项受阻` : "等待运行对账","green")}
      ${kpi("筛选与 Batch 装箱","layers",p.batch_count == null ? "—" : `${num(p.batch_count)} 包`,`准入 ${num(p.test_classes)} 类 · 过滤 ${num(p.filtered)} 类 · ${num(p.agent_calls)} 次调用`,"purple")}
      ${kpi("编译错误收敛","build",p.compile_final_errors == null ? "—" : p.compile_first_errors == null ? `${num(p.compile_final_errors)} 项` : `${num(p.compile_first_errors)} → ${num(p.compile_final_errors)}`,
            p.compile_first_errors == null ? "留档未包含首轮编译诊断" : `${num(p.feedback_fixed)} 个槽位经反馈修复`)}
      ${kpi("质量护栏 · 变异检出","shield",pct(p.mutation_score),`弱断言 ${num(d.PASS_WEAK_WARNING)} · 漏跑 ${num(d.COUNT_MISMATCH)} · 检出 ${num(p.mutation_killed)}/${num(p.mutation_valid)}`,"amber")}
    </div>
    <div class="section dashboard-split">
      ${panel("七档对账分布","按 Java 测试方法对账 · 点击图例查看用例",p.has_comparison ? distribution(d) : empty("暂无对账结果"))}
      ${panel("运行路径","从源端基准到目标端验证",
          `<ol class="mini-path">${runPath.map(([glyph,label,value]) => `<li><span class="mini-icon">${icon(glyph)}</span><strong>${label}</strong><small>${esc(value)}</small></li>`).join("")}</ol>`,
          '<a class="link-button" href="#pipeline">查看流水线</a>')}
    </div>
    <section class="section"><div class="section-heading"><div><h2>跨项目对比</h2><p>对齐范围随目标接口变化 · Java 以实例计，通过率以方法计</p></div></div><div class="comparisons">${comparisons}</div></section>
    <div class="section">${panel("变异检出明细",p.mutation_valid == null ? "等待变异报告" : `${num(p.mutation_killed)} / ${num(p.mutation_valid)} 个有效变异被检出`,mutants(data.mutation))}</div>`;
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
  const max = Math.max(...batches.map(row => row.packet_bytes || 0),1);
  return `<svg class="batch-chart" role="img" aria-label="Batch 包体大小，单位 KiB" viewBox="0 0 ${width} 207">
    ${[0,.5,1].map(n => { const y = 175 - 145*n;
      return `<line class="grid" x1="45" y1="${y}" x2="${width-10}" y2="${y}"/><text x="7" y="${y+4}">${num(n*max/1024)}</text>`; }).join("")}
    ${batches.map((row,i) => { const x = 47+i*interval, h = (row.packet_bytes || 0)*145/max;
      return `<rect class="bar ${row.kind === "infra" ? "infra" : ""}" x="${x}" y="${175-h}" width="${Math.max(8,interval-9)}" height="${h}" rx="3">
        <title>${esc(row.batch_id)} · ${esc(row.target_file)} · ${num(row.packet_bytes)} B</title></rect><text x="${x}" y="195">${String(i+1).padStart(2,"0")}</text>`; }).join("")}</svg>`;
}

function stepContents(data, step) {
  const p = data.project, details = step.details;
  const showFacts = values => facts(values.map(([label,key]) => [label,num(details[key])]));
  switch (step.step) {
    case 0: {
      const symbols = [...(data.symbols.types || []),...(data.symbols.callables || [])].filter(row => (row.modifiers || []).includes("public"));
      return facts([["准入类",num(p.test_classes)],["过滤类",num(p.filtered)],["辅助文件",num(p.support_files)],["公开签名",symbols.length]])
        + `<div class="split-list">${listBox("准入与辅助文件",[...(data.selection.selected_test_files || []),...(data.selection.test_support_files || [])])}
          ${listBox("过滤文件",(data.selection.skipped_unsupported || []).map(x => x.file))}</div>`
        + `<details class="fold"><summary>查看 C03 公开签名</summary>${listBox("真实目标签名",symbols.map(x => `${x.qualified_name} · ${x.signature}`))}</details>`;
    }
    case 1: return showFacts([["文件","files"],["类","classes"],["成员","members"]]);
    case 2: return showFacts([["覆盖请求","requested"],["覆盖采集","collected"]]);
    case 3: return showFacts([["通过","passed"],["失败","failed"],["跳过","skipped"]]);
    case 4: return showFacts([["槽位","slots"],["受阻成员","blocked"]]);
    case 5: return facts([["Batch",num(p.batch_count)],["装箱槽位",num(p.batch_slots)],["基建包",data.batches.filter(row => row.kind === "infra").length]])
      + charts(data.batches)
      + table(["批次","目标文件","类型","槽位","Java 源码行","字节"],data.batches.map(row => [esc(row.batch_id),esc(row.target_file || "—"),
          row.kind === "infra" ? badge("基建","violet") : badge("测试","info"),num(row.slot_ids?.length),num(row.source_lines),num(row.packet_bytes)]));
    case 6: return facts([["调用",num(p.agent_calls)],["累计耗时",`${num(p.agent_seconds)} s`],["已有响应",num(details.batches_with_response)],["配置模式",p.mode || "—"]])
      + table(["阶段","输入包 / 批次","包体","耗时","方式 / 状态"],data.metrics.map(row => [
        esc(row.stage),esc(row.packet || row.responses?.join("、") || "—"),`${num(row.packet_bytes)} B`,`${num(row.elapsed_sec)} s`,`${esc(row.mode || "CLI")} · ${esc(row.status || "—")}`]));
    case 7: return showFacts([["槽位行号","slot_lines"]]) + listBox("已发布测试文件",details.published_tests || []);
    case 8: return showFacts([["仓颉发现","discovered"],["仓颉通过","passed"]]) + mutants(data.mutation);
    case 9: return facts([["已修复",p.feedback_fixed],["目标行为差异",p.target_diffs]]) + table(["轮次","编译状态","报错数","失败槽位"],
      data.rounds.map(row => [row.round ? `反馈 ${row.round}` : "首轮",esc(row.status),num(row.errors),esc(row.failed_slots.join("、") || "—")]))
      + '<p class="section"><a href="#highlights" class="link-button">查看单槽位修复与业务证据</a></p>';
    default: return "";
  }
}
function showPipeline(data) {
  const active = data.steps[state.step];
  view.innerHTML = heading("流水线与降耗","从 Step 0 前置门控到 Step 9 单槽位反馈 · 点击步骤查看真实产物")
    + `<div class="step-legend">${badge("0-Token 程序执行","info",true)}${badge("无状态 Batch SubAgent","violet",true)}${badge("单槽位反馈","good",true)}</div>
      <div class="step-strip" aria-label="流程步骤">${data.steps.map(row => `<button class="step ${row.kind} ${row.step === state.step ? "selected" : ""}" type="button" data-step="${row.step}" aria-pressed="${row.step === state.step}">
        <span class="step-num">STEP ${row.step}</span><b>${esc(row.name)}</b><small>${row.status === "done" ? "已记录" : "暂无记录"}</small></button>`).join("")}</div>
      <div class="section">${panel(`Step ${active.step} · ${active.name}`,active.description,stepContents(data,active),badge(active.status === "done" ? "已记录" : "待运行",active.status === "done" ? "good" : ""))}</div>`;
}

function highlight(line) {
  const syntax = /(\/\/.*$|\/\*.*?(?:\*\/|$)|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|@\w+|\b(?:package|import|class|public|private|protected|static|final|void|func|let|var|new|return|throw|throws|if|else|for|while|in|match|case|try|catch|spawn|true|false|null|None|Some|assert|init|interface|extends)\b|\b\d+(?:\.\d+)?\b|\b[A-Z][a-zA-Z0-9_]*\b)/g;
  let result = "", end = 0;
  for (const match of line.matchAll(syntax)) {
    const token = match[0];
    const tone = token.startsWith("//") || token.startsWith("/*") ? "comment" : /^["']/.test(token) ? "string" :
      /^\d/.test(token) ? "number" : /^[A-Z]/.test(token) && !["Some","None"].includes(token) ? "type" : "key";
    result += esc(line.slice(end,match.index)) + `<span class="tok-${tone}">${esc(token)}</span>`;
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
  const names = {passed:"通过",failed:"失败",error:"错误",skipped:"跳过",not_found:"未实跑",not_recorded:"未记录"};
  return badge(names[value] || value || "未记录",({passed:"good",failed:"bad",error:"bad",skipped:"warn"})[value] || "");
}
function caseDetail(row) {
  const output = $("#case-detail");
  if (!row) { output.innerHTML = empty("没有匹配的用例","可以切换状态或清空搜索词。"); return; }
  const [label,tone] = tiers[row.verdict] || [row.verdict,""];
  const note = row.target_behavior_diff || row.note;
  output.innerHTML = `<div class="detail-head"><h2>${esc(row.method)}</h2><p class="mono">${esc(row.class_name)}${row.slot_id ? " · "+esc(row.slot_id) : ""}</p>
    <div class="actions">${badge(label,tone,true)}<span class="muted">Java</span>${resultBadge(row.java_status)}
    <span class="muted">仓颉</span>${resultBadge(row.cangjie_status)}</div></div>
    ${note ? `<div class="note-box">${esc(note)}</div>` : ""}
    <div class="code-grid">${codeCard("Java 原始测试",row.java)}${codeCard("仓颉生成测试",row.cangjie,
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
    + [...groups].map(([name,rows]) => `<div class="list-group" title="${esc(name)}">${esc(name.split(".").at(-1))} · ${rows.length}</div>`
      + rows.map(row => {
        const [label,tone] = tiers[row.verdict] || [row.verdict,""];
        return `<button class="case-row ${row.id === state.caseId ? "selected" : ""}" type="button" data-case="${esc(row.id)}" aria-pressed="${row.id === state.caseId}">
          <i class="status-mark ${tone}"></i><span><strong>${esc(row.method)}</strong><small>${esc(label)}</small></span></button>`;
      }).join("")).join("");
  caseDetail(matches.find(row => row.id === state.caseId));
}

function showCases(cases) {
  view.innerHTML = heading("测试代码对照","按类筛选用例，对照原始测试、译文和槽位行号。");
  if (!cases.length) { view.innerHTML += `<div class="panel">${empty("暂无用例对账","运行完成后，这里会显示仓颉槽位与 Java 原文。")}</div>`; return; }
  view.innerHTML += `<div class="explorer"><section class="panel"><div class="case-tools">
    <label class="search">${icon("search")}<input type="search" class="field" id="case-query" aria-label="搜索测试方法" placeholder="搜索测试方法、槽位…" value="${esc(state.query)}"></label>
    <select id="case-filter" aria-label="按对账状态筛选"><option value="">全部对账状态</option>
    ${Object.entries(tiers).map(([key,[label]]) => `<option value="${key}"${state.tier === key ? " selected" : ""}>${label}</option>`).join("")}</select>
    </div><div class="list-pane" id="case-list"></div></section><section class="panel detail" id="case-detail"></section></div>`;
  updateCaseList(cases);
  $("#case-query").addEventListener("input", event => { state.query = event.target.value; updateCaseList(cases); });
  $("#case-filter").addEventListener("change", event => { state.tier = event.target.value; updateCaseList(cases); });
  $("#case-list").addEventListener("click", event => {
    const button = event.target.closest("[data-case]");
    if (!button) return;
    state.caseId = button.dataset.case;
    $("#case-list").querySelectorAll("[data-case]").forEach(row => {
      row.classList.toggle("selected",row === button);
      row.setAttribute("aria-pressed",row === button);
    });
    caseDetail(cases.find(row => row.id === state.caseId));
  });
}

function lineDiff(before, after) {
  const left = before.split("\n"), right = after.split("\n");
  if (left.length * right.length > 250000) return [
    ...left.map((line,i) => ["del",i+1,"",line]), ...right.map((line,i) => ["add","",i+1,line])];
  const lengths = Array.from({length:left.length+1},() => new Uint16Array(right.length+1));
  for (let a=left.length-1; a>=0; a--) for (let b=right.length-1; b>=0; b--) {
    lengths[a][b] = left[a] === right[b] ? lengths[a+1][b+1]+1 : Math.max(lengths[a+1][b],lengths[a][b+1]);
  }
  const rows = [];
  let a=0, b=0;
  while (a < left.length || b < right.length) {
    if (a < left.length && b < right.length && left[a] === right[b]) {
      rows.push(["same",a+1,b+1,left[a]]); a++; b++;
    } else if (a < left.length && (b === right.length || lengths[a+1][b] >= lengths[a][b+1])) {
      rows.push(["del",a+1,"",left[a]]); a++;
    } else {
      rows.push(["add","",b+1,right[b]]); b++;
    }
  }
  return rows;
}
function diffCard(item) {
  return `<div class="snippet-stack"><div class="code-card"><div class="code-title"><strong>修复前 / 修复后</strong><small>− 删除行 · + 新增行 · 片段相对行号</small></div>
    <div class="code-scroll" tabindex="0"><table class="diff-table" aria-label="单槽位行级差异"><tbody>
    ${lineDiff(item.before,item.after).map(([kind,a,b,line]) => `<tr class="${kind}"><td class="number">${a}</td><td class="number">${b}</td>
      <td class="sign">${kind==="add" ? "+" : kind==="del" ? "−" : " "}</td><td>${highlight(line)}</td></tr>`).join("")}</tbody></table></div></div></div>`;
}
function showHighlights(data) {
  const fixed = state.highlightTab === "fixed", cases = data[state.highlightTab];
  let item = cases.find(row => row.id === state.highlightId) || cases[0];
  state.highlightId = item?.id || "";
  view.innerHTML = heading("答辩高光","追溯诊断、单槽位修复和目标库行为差异。")
    + `<div class="tabs" role="tablist" aria-label="高光类别">
      <button class="tab" type="button" role="tab" aria-selected="${fixed}" data-hl-tab="fixed">编译报错与修复 Diff · ${data.fixed.length}</button>
      <button class="tab" type="button" role="tab" aria-selected="${!fixed}" data-hl-tab="target_behavior_diff">目标库行为差异 · ${data.target_behavior_diff.length}</button></div>`;
  if (!item) {
    view.innerHTML += `<div class="panel">${empty(fixed ? "暂无已留档的修复" : "暂无确认的目标行为差异","该项目未生成对应的 Step 9 响应。")}</div>`;
    return;
  }
  view.innerHTML += `<div class="highlight-panel"><section class="panel"><div class="highlight-list">
    ${cases.map(row => `<button type="button" class="case-row ${row===item ? "selected" : ""}" aria-pressed="${row===item}" data-hl-id="${esc(row.id)}">
      <i class="status-mark ${fixed ? "good" : "warn"}"></i><span><strong>${esc(row.case?.split("#").at(-1) || row.slot_id)}</strong><small>${esc(row.id)}</small></span></button>`).join("")}
    </div></section><section class="panel detail"><div class="detail-head"><h2>${esc(item.case?.split("#").at(-1) || item.slot_id)}</h2>
      <div class="actions">${badge(`第 ${item.round} 轮`,"info")}${badge(item.trigger || "反馈",fixed ? "good" : "warn")}
      <span class="mono muted">${esc(item.slot_id)}</span><a class="link-button" href="#cases?case=${encodeURIComponent(item.slot_id)}">追溯测试代码</a></div></div>
      ${item.evidence ? `<div class="evidence"><strong>${fixed ? "原始编译诊断" : "实际与预期的运行差异"}</strong><pre>${esc(item.evidence)}</pre></div>` : ""}
      ${item.explanation ? `<div class="note-box">${esc(item.explanation)}</div>` : ""}
      ${fixed ? diffCard(item) : `<div class="snippet-stack">${item.target_sources.length
        ? item.target_sources.map(snippet => codeCard("仓颉业务源码",snippet,"",true)).join("") : empty("说明中没有可解析的目标文件行号")}</div>`}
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
  live.controlsChanged();
}
function showRunner(data) {
  const commands = [
    ["preflight","filter","现场跑 Preflight","签名提取和前置筛选","约 3 秒"],
    ["verify","check","现场跑 Verify","编译已发布测试并实跑对账","约 3–5 秒"],
    ["mutate","shield","现场跑 Mutate","在隔离副本中执行轻量变异","约 15 秒"],
  ];
  view.innerHTML = heading("现场实跑",`当前项目 ${data.project.id} · 启动后实时接收总控输出。`)
    + `<div class="runner-options">${commands.map(([cmd,glyph,title,description,duration]) => `<section class="panel run-tile">
      <span class="kpi-icon">${icon(glyph)}</span><h2>${title}</h2><p>${description} · ${duration}</p>
      <button class="button ${cmd==="verify" ? "primary" : "secondary"}" type="button" data-command="${cmd}">${icon("play")}运行 ${cmd}</button></section>`).join("")}</div>
      <section class="terminal"><div class="terminal-header"><strong>实时输出</strong><button type="button" id="clear-terminal">清空</button></div>
      <pre class="terminal-log" id="terminal-log" tabindex="0">${esc(state.terminal.join("\n") || "等待启动命令，或在下方查看历史日志。")}</pre>
      <div class="terminal-footer" id="run-state" role="status">${esc(state.runLabel)}</div></section>
      <div class="section">${panel("历史原始日志","读取当前项目日志并去除 ANSI 控制字符",data.logs.length ?
        `<div class="log-control"><select id="log-name" aria-label="历史日志">${data.logs.map(row => `<option value="${esc(row.name)}">${esc(row.label)} · ${esc(row.name)}</option>`).join("")}</select>
          <button class="button secondary" id="read-log" type="button">查看日志</button></div><pre id="historical-log" class="artifact-text" hidden></pre>` : empty("暂无历史日志"))}</div>`;
  runnerStatus();
  $("#terminal-log").scrollTop = $("#terminal-log").scrollHeight;
  $("#clear-terminal").onclick = () => { state.terminal=[]; $("#terminal-log").textContent=""; };
  $("#read-log")?.addEventListener("click",async () => {
    const output = $("#historical-log"), name = $("#log-name").value.split("/").map(encodeURIComponent).join("/");
    output.hidden = false;
    output.textContent = "正在读取日志…";
    try {
      const log = await api(`/api/projects/${state.project}/logs/${name}`);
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
async function run(cmd, batch = undefined) {
  if (state.active) return;
  state.active = true;
  state.runLabel = "正在启动总控";
  runnerStatus();
  try {
    const job = await api("/api/projects/" + state.project + "/run", {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({cmd, run_name:state.runName, batch_max_methods:batch}),
    });
    state.cache.clear();
    state.terminal = [];
    state.project = job.project_id;
    const project = state.projects.find(item => item.id === job.project_id);
    if (project && !project.runs.includes(job.run_name)) project.runs.push(job.run_name);
    projectPicker.value = job.project_id;
    fillRunPicker(job.run_name);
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
      runnerStatus();
    }
  }
}
async function stopJob() {
  const job = state.active;
  if (!job?.job_id || job.stopping) return;
  try {
    await api("/api/jobs/" + job.job_id + "/stop", {method:"POST"});
    if (state.active === job) {
      job.stopping = true;
      state.runLabel = "正在停止进程树";
      runnerStatus();
    }
  } catch (error) { notice(error.message); }
}

async function render() {
  const token = ++state.sequence, {page} = route();
  $("#breadcrumb").textContent = pages[page];
  document.body.dataset.page = page;
  document.querySelectorAll("[data-tab-page]").forEach(link => {
    if (link.dataset.tabPage === page) link.setAttribute("aria-current","page");
    else link.removeAttribute("aria-current");
  });
  if (page === "workbench") {
    await live.open();
    return;
  }
  live.close();
  document.querySelectorAll("#navigation a").forEach(link => {
    link.title = pages[link.dataset.page];
    if (link.dataset.page === page) link.setAttribute("aria-current","page");
    else link.removeAttribute("aria-current");
  });
  if (!state.project) {
    view.innerHTML = `<div class="panel">${empty("未发现项目配置")}</div>`;
    return;
  }
  const name = page === "cases" || page === "highlights" ? page : "workbench";
  if (!state.cache.has(`${state.project}/${name}`)) view.innerHTML = `<div class="panel empty">读取${pages[page]}…</div>`;
  try {
    const data = await resource(name);
    if (token === state.sequence) ({overview:showOverview,pipeline:showPipeline,cases:showCases,highlights:showHighlights,runner:showRunner})[page](data);
  } catch (error) {
    if (token === state.sequence) view.innerHTML = `<div class="panel">${empty("读取出错",error.message)}</div>`;
  }
}
view.addEventListener("click",event => {
  const button = event.target.closest("button");
  if (!button) return;
  const data = button.dataset;
  if (data.project) selectProject(data.project);
  if (data.filter) location.hash = `cases?status=${data.filter}`;
  if (data.step != null) { state.step=Number(data.step); render(); }
  if (data.hlTab) { state.highlightTab=data.hlTab; state.highlightId=""; render(); }
  if (data.hlId) { state.highlightId=data.hlId; render(); }
  if (data.command) run(data.command);
});
function syncRoute() {
  const {page,params} = route();
  if (page === "cases") {
    state.tier=params.get("status") || "";
    state.caseId=params.get("case") || "";
    state.query="";
  }
}
window.addEventListener("hashchange",() => { syncRoute(); window.scrollTo({top:0,behavior:"instant"}); render(); });
const live = createWorkbench({
  view, state, api, esc, icon, badge, codeCard, diffCard, resultBadge, empty,
  notice, run, stopJob, connectJob,
});
projectPicker.addEventListener("change",event => selectProject(event.target.value));
runPicker.addEventListener("change",event => {
  state.runName = event.target.value;
  state.caseId = state.tier = state.query = state.highlightId = "";
  render();
});
$("#refresh").addEventListener("click",() => refresh().then(() => notice("已刷新本地运行产物")).catch(error => notice(error.message)));
$("#theme").addEventListener("click",() => theme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
document.querySelectorAll("[data-icon]").forEach(node => { node.innerHTML=icon(node.dataset.icon); });
let initialTheme = "light";
try { initialTheme=localStorage.getItem("cj-console-theme") === "dark" ? "dark" : "light"; } catch {}
theme(initialTheme);
syncRoute();
const selected = new URLSearchParams(location.search);
const hashParams = route().params;
loadProjects(selected.get("project") || hashParams.get("project"), selected.get("run") || hashParams.get("run")).then(render).catch(error => {
  view.innerHTML = `<div class="panel">${empty("无法连接本地项目服务",error.message)}</div>`;
});
