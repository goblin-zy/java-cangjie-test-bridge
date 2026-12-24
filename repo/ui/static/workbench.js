export const liveEvents = ["stage_start","stage_done","stage_failed","stage_waiting","java_cases_ready","skeleton_ready",
  "batch_packed","slot_translated","slot_blocked","compile_done","slot_fixed","verify_done","mutate_done","workspace_changed","stopping"];

const filters = [
  ["all","全部"], ["waiting","等待翻译"], ["translated","已翻译"], ["verified","验证通过"],
  ["compile_fail","编译失败"], ["fixed","已修复"], ["difference","目标库差异"], ["blocked","受阻"],
];
const stageAliases = {
  "00_precheck":"01_test_scope",
  "prepare":"context",
  "project_materials":"context",
  "08_java_baseline":"08_runtime_validation",
  "08b_mutation":"08_runtime_validation",
  "verification":"08_runtime_validation",
};
const PAGE_STEP = 10;
const RUN_NAME_RE = /^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$/;
const number = new Intl.NumberFormat("zh-CN", {maximumFractionDigits:1});
const bytes = size => size < 1024 ? size + " B" : size < 1024 * 1024 ? number.format(size/1024) + " KiB" : number.format(size/(1024*1024)) + " MiB";
const leaf = path => String(path || "").split("/").at(-1);
const formatTime = seconds => {
  const value = Math.max(0, Math.floor(seconds));
  const h = Math.floor(value / 3600);
  const m = Math.floor((value % 3600) / 60);
  const s = value % 60;
  return h > 0
    ? [h, m, s].map(n => String(n).padStart(2, "0")).join(":")
    : [m, s].map(n => String(n).padStart(2, "0")).join(":");
};

export function createWorkbench({
  view, state, api, esc, icon, badge, codeCard, diffCard, resultBadge, empty, notice,
  run, stopJob, connectJob, fmtTokens, fmtDuration, pct, num, runBadgeMeta, diagnosisCard, precheckCard,
}) {
  let data = null, selection = null, generation = 0, filter = "all", testClass = "", query = "", follow = true;
  let stageKey = "01_test_scope", batchSize = "12", currentText = "", expandedTerminal = true;
  let fileFilter = "", page = 1, pageSize = PAGE_STEP, customRunName = "", lastFiles = [];
  let refreshTimer, fileTimer, fetching = false, refreshAgain = false, active = false;
  const expanded = new Set();
  const $ = selector => view.querySelector(selector);
  const projectUrl = () => "/api/projects/" + state.project;
  const runQuery = () => state.runName && state.runName !== "new" ? "?run=" + encodeURIComponent(state.runName) : "";

  function matches(row, mode) {
    const blocked = row.verdict === "BLOCKED_UNSUPPORTED" || row.mapping_status === "blocked" ||
      ["unsupported","blocked","deferred"].includes(row.translation_status);
    const translated = Boolean(row.cangjie || row.fragment?.code);
    const compileFail = row.verdict === "COMPILE_FAIL" || row.translation_status === "compile_fail" || Boolean(row.diagnostics?.length);
    switch (mode) {
      case "waiting": return !translated && !blocked;
      case "translated": return translated;
      case "verified": return row.verdict === "PASS_VERIFIED" || row.verdict === "PASS_WEAK_WARNING";
      case "compile_fail": return compileFail;
      case "fixed": return Boolean(row.feedback?.some(item => item.after));
      case "difference": return Boolean(row.target_behavior_diff || row.feedback?.some(item => item.trigger === "EXEC_MISMATCH" && !item.after));
      case "blocked": return blocked;
      default: return true;
    }
  }

  function stepLabel(step) {
    if (step.status === "partial") {
      if (step.key === "05_cangjie_skeleton") return "部分放行";
      if (step.key === "08_runtime_validation") return "实跑全过";
      if (step.key === "09_feedback") return "已收敛";
      return "部分完成";
    }
    if (step.status === "failed" && step.key === "01_test_scope" && data?.precheck?.status === "failed") {
      return "预检失败";
    }
    return ({running:"运行中", done:"已完成", passed:"已通过", failed:"失败", stopped:"已停止", waiting:"待交接", pending:"未开始"})[step.status] || "未开始";
  }

  function stepHint(step) {
    const d = step.details || {};
    switch (step.step) {
      case 0: return d.precheck?.status === "failed" ? `${(d.precheck.failed_checks || []).length} 项未过` : (d.counts?.selected_tests ? `${d.counts.selected_tests} 测试类` : "");
      case 1: return d.members ? `${d.members} 成员` : "";
      case 2: return d.static_index?.types ? `${d.static_index.types} 类型` : "";
      case 3: return d.shards ? `${d.shards} 片` : (d.items ? `${d.items} 条目` : "");
      case 4: return d.slots ? `${d.slots} 槽${d.blocked_count ? `/${d.blocked_count}阻` : ""}` : (d.parts_count ? `${d.parts_count} 片` : "");
      case 5: return d.batches ? `${d.batches} 包` : "";
      case 6: return d.batches_total ? `${d.batches_with_response || 0}/${d.batches_total} 包` : "";
      case 7: return d.published_tests?.length ? `${d.published_tests.length} 文件` : "";
      case 8: return d.discovered ? `${d.passed ?? 0}/${d.discovered}` : (d.compile_errors ? `${d.compile_errors} 编译错` : "");
      case 9: return d.rounds ? `${d.rounds} 轮${d.fixed ? `/${d.fixed}修` : ""}` : "";
      default: return "";
    }
  }

  function controlsChanged() {
    if (!active || !$("#wb-timer")) return;
    const job = state.active, busy = Boolean(job);
    view.querySelectorAll("[data-live-cmd]").forEach(button => {
      const cmd = button.dataset.liveCmd;
      button.disabled = busy || (state.runName === "new" && cmd !== "run" && cmd !== "check");
    });
    $("#wb-batch").disabled = busy;
    if ($("#wb-custom-run")) $("#wb-custom-run").disabled = busy;
    $("#wb-stop").hidden = !job?.job_id;
    $("#wb-stop").disabled = Boolean(job?.stopping);
    $("#wb-run-status").textContent = state.runLabel;
    $("#wb-timer").textContent = busy && state.activeSince ? formatTime((Date.now() - state.activeSince) / 1000) : "00:00";
  }
  setInterval(controlsChanged, 250);

  function logChanged() {
    const terminal = $("#wb-terminal-log");
    if (terminal) {
      terminal.textContent = state.terminal.join("\n") || "等待启动总控或点击「预检查」做零额度校验。";
      terminal.scrollTop = terminal.scrollHeight;
    }
  }

  function renderTelemetry() {
    const box = $("#wb-telemetry");
    if (!box || !data) return;
    const p = data.project || {};
    const lp = data.live_progress || {};
    const sc = p.slot_status_counts || {};
    const [badgeText, badgeTone] = runBadgeMeta(p.run_badge);

    // 1. Outcome / pass rate
    let outcomeVal = "等待运行", outcomeSub = "点击「预检查」或「启动完整迁移」", outcomeTone = "";
    if (p.precheck_status === "failed") {
      outcomeVal = "预检未过";
      outcomeSub = `失败项：${(p.precheck_failed || []).join("、") || "详见报告"}`;
      outcomeTone = "bad";
    } else if (p.has_comparison) {
      outcomeVal = pct(p.pass_rate);
      outcomeSub = `实跑 ${num(p.cj_passed)}/${num(p.cj_total)} · 全范围 ${pct(p.full_scope_pass_rate)} · 受阻 ${num(p.distribution?.BLOCKED_UNSUPPORTED)}`;
      outcomeTone = p.executed_all_passed ? "good" : "warn";
    } else if (p.compile_status === "compile_failed") {
      outcomeVal = `${num(p.compile_final_errors)} 处编译错`;
      outcomeSub = p.diagnosis_action ? `诊断：${p.diagnosis_action}` : "可点击下方诊断卡定位根因";
      outcomeTone = "bad";
    } else if (state.active) {
      outcomeVal = "执行中";
      outcomeSub = lp.last_call ? `最近：${lp.last_call.stage} (${fmtDuration(lp.last_call.elapsed_sec)})` : "正在初始化流水线";
      outcomeTone = "info";
    } else if (state.runName !== "new" && p.status !== "new") {
      outcomeVal = badgeText;
      outcomeSub = `Java ${num(p.java_files)} 文件 · 仓颉 ${num(p.cj_files)} 文件`;
    }

    // 2. Slot delivery
    const translatedCount = data.cases.filter(r => matches(r, "translated")).length;
    const blockedCount = (sc.blocked || 0) + (sc.unsupported || 0) || data.cases.filter(r => matches(r, "blocked")).length;
    const deferredCount = sc.deferred || 0;
    const isolatedCount = p.isolated_slots || 0;
    const totalCases = data.cases.length;
    const slotVal = totalCases ? `${num(translatedCount)} / ${num(totalCases)}` : "—";
    const slotSub = totalCases
      ? `受阻 ${num(blockedCount)} · 暂缓 ${num(deferredCount)} · 隔离 ${num(isolatedCount)}`
      : `测试文件 ${num(p.test_classes)} · 辅助 ${num(p.support_files)}`;

    // 3. Calls & Tokens
    const calls = p.agent_calls ?? lp.total_calls ?? 0;
    const tokens = p.total_tokens ?? lp.total_tokens ?? 0;
    const tokVal = tokens ? fmtTokens(tokens) : "0";
    const tokSub = calls
      ? `${num(calls)} 次模型调用${p.cost_scope === "full_from_scratch" ? " · 从零全量" : ""}`
      : "尚未产生模型调用（0 Token）";

    // 4. Dual-side build & execution summary (Java baseline vs Cangjie compile/run)
    const jc = p.java_counts || {};
    const fixRounds = data.rounds?.length ? Math.max(0, data.rounds.length - 1) : 0;
    let execVal = "待编译验证", execSub = `Java ${num(p.java_files)} 源文件 · 仓颉 ${num(p.cj_files)} 源文件`, execTone = "";
    if (p.cj_total != null) {
      execVal = `仓颉 ${num(p.cj_passed)} / ${num(p.cj_total)}`;
      execSub = `Java ${num(jc.passed)} 过/${num(jc.failed || 0)} 败 · 编译 0 错 · 修复 ${num(fixRounds)} 轮`;
      execTone = p.executed_all_passed ? "good" : "warn";
    } else if (p.compile_status === "compile_failed") {
      execVal = `编译 ${num(p.compile_final_errors)} 处错误`;
      execSub = `${jc.passed != null ? `Java ${num(jc.passed)} 过/${num(jc.failed || 0)} 败 · ` : ""}修复 ${num(fixRounds)} 轮`;
      execTone = "bad";
    } else if (jc.passed != null) {
      execVal = `Java ${num(jc.passed)} 通过`;
      execSub = `Java 失败 ${num(jc.failed || 0)} · 等待仓颉编译实跑`;
      execTone = "info";
    }

    box.innerHTML = `
      <div class="wb-stat ${outcomeTone}"><span class="wb-stat-label">验证结果 ${badge(badgeText, badgeTone)}</span><strong class="wb-stat-value">${esc(outcomeVal)}</strong><small>${esc(outcomeSub)}</small></div>
      <div class="wb-stat"><span class="wb-stat-label">槽位交付进度</span><strong class="wb-stat-value">${esc(slotVal)}</strong><small>${esc(slotSub)}</small></div>
      <div class="wb-stat"><span class="wb-stat-label">CLI Token 消耗</span><strong class="wb-stat-value" title="${esc(String(tokens))} tokens">${esc(tokVal)}</strong><small>${esc(tokSub)}</small></div>
      <div class="wb-stat ${execTone}"><span class="wb-stat-label">双端编译与实跑 ${p.compile_status === "ok" ? badge("编译 0 错", "good") : ""}</span><strong class="wb-stat-value">${esc(execVal)}</strong><small title="${esc(execSub)}">${esc(execSub)}</small></div>`;
  }

  function renderBanner() {
    const host = $("#wb-banner");
    if (!host || !data) return;
    const p = data.project || {};
    const precheck = data.precheck || {};
    const diag = data.diagnosis || {};
    const parts = [];

    if (precheck.status === "failed") {
      parts.push(`<div class="wb-alert bad">
        <div class="wb-alert-head"><strong>项目预检查未通过（0 Token 止损）</strong>
          <div class="actions"><button type="button" class="link-button" data-wb-file="work/00-precheck/precheck_report.json">查看 precheck_report.json</button></div>
        </div>
        ${precheckCard(precheck, true)}
      </div>`);
    } else if (diag.overall_failed && !p.executed_all_passed) {
      parts.push(`<div class="wb-alert bad">
        <div class="wb-alert-head"><strong>验证失败 · 根因自动诊断（优化 11）</strong>
          <div class="actions">
            <button type="button" class="link-button" data-wb-file="logs/cjc_compile.log">查看编译日志</button>
            <button type="button" class="link-button" data-wb-file="results/summary_report.md">查看汇总报告</button>
          </div>
        </div>
        ${diagnosisCard(diag)}
      </div>`);
    } else if (p.executed_all_passed && p.verification_status === "failed") {
      const missed = p.distribution?.COUNT_MISMATCH || 0;
      const blocked = p.distribution?.BLOCKED_UNSUPPORTED || 0;
      const reasonTail = missed
        ? `因存在 ${num(blocked)} 项合法受阻与 ${num(missed)} 项未执行/暂缓槽位`
        : `因存在 ${num(blocked)} 项合法受阻/暂缓槽位`;
      parts.push(`<div class="wb-alert teal">
        <div class="wb-alert-head">
          <div><strong>实跑已 100% 通过（${num(p.cj_passed)} / ${num(p.cj_total)}）· 编译 0 错误</strong>
          <p class="muted">可迁移通过率 ${pct(p.pass_rate)}（全范围 ${pct(p.full_scope_pass_rate)}）；${reasonTail}，总控 CLI 按严格对账口径返回退出码 1。</p></div>
          <div class="actions"><button type="button" class="button secondary" data-wb-file="results/summary_report.md">预览汇总报告</button></div>
        </div>
      </div>`);
    }
    host.innerHTML = parts.join("");
    host.hidden = parts.length === 0;
  }

  function blankNewRunSnapshot(result) {
    const base = result.project || {};
    return {
      ...result,
      project: {
        ...base,
        run_name: "new",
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
        total_tokens: 0,
        agent_calls: 0,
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
        distribution: {},
        cost_scope: null,
      },
      cases: [],
      precheck: {},
      diagnosis: {},
      audits: {},
      stage_metrics: [],
      step_timings: [],
      live_progress: {},
      rounds: [],
      batch_count: 0,
      summary_json: {},
      last_job: {},
      active_job: null,
      steps: (result.steps || []).map(item => ({...item, status: "pending", file_count: 0, wall_clock_sec: null, details: {}})),
    };
  }

  function frame() {
    const isNew = state.runName === "new";
    const runLabel = isNew ? (customRunName.trim() ? `待创建：${customRunName.trim()}` : "待创建新轮次（自动编号）") : state.runName;
    view.innerHTML = `<section class="wb-mast">
      <div class="wb-mast-title">
        <div class="wb-title-row"><h1>实时迁移工作台</h1><span id="wb-head-meta" class="wb-head-meta"></span></div>
        <p>${esc(state.project)} <span>·</span> <span id="wb-run-subtitle">${esc(runLabel)}</span></p>
      </div>
      <div class="wb-controls">
        ${isNew ? `<label class="wb-batch-label wb-name-label">新轮次名称（可选）<input id="wb-custom-run" type="text" class="field mono" placeholder="留空自动 run-001" maxlength="80" value="${esc(customRunName)}" aria-label="自定义新轮次名称"></label>` : ""}
        <label class="wb-batch-label">Batch 粒度 <select id="wb-batch" aria-label="Batch 粒度">
          <option value="12">每批 12 条（推荐）</option><option value="3">每批 3 条（小批）</option><option value="1">逐条 1 条</option>
        </select></label>
        <div class="actions">
          <button type="button" class="button secondary" data-live-cmd="check" title="检查依赖并预编译，0 Token 消耗，不创建正式轮次">${icon("check")}预检查</button>
          <button type="button" class="button primary" data-live-cmd="run">${icon("play")}启动完整迁移</button>
          <button type="button" class="button secondary" data-live-cmd="verify">仅编译验证</button>
          <button type="button" class="button secondary" data-live-cmd="mutate">变异检出</button>
          <button id="wb-stop" type="button" class="button wb-stop" hidden><i></i>停止</button>
        </div>
        <span id="wb-timer" class="mono wb-timer">00:00</span>
      </div>
    </section>
    <section id="wb-telemetry" class="wb-telemetry"></section>
    <section class="wb-flow panel"><div class="wb-flow-head"><h2>迁移进程</h2><div class="actions">
      ${badge("0-Token 程序","info",true)}${badge("SubAgent","violet",true)}${badge("反馈闭环","good",true)}</div>
      <span id="wb-run-status" role="status"></span></div><div id="wb-steps" class="wb-step-strip"></div>
    </section>
    <section id="wb-banner" class="section" hidden></section>
    <div class="wb-body"><aside class="wb-left">
      <section class="panel wb-files"><div class="panel-head"><div><h2>进程产出</h2><p id="wb-file-step">选择任一步骤查看真实文件</p></div></div>
        <div id="wb-file-search-wrap" class="wb-file-search" hidden><input id="wb-file-search" type="search" class="field" placeholder="筛选当前步骤文件…" aria-label="筛选步骤文件"></div>
        <div id="wb-files-area">${empty("等待选择阶段")}</div></section>
      <section class="terminal wb-terminal"><div class="terminal-header"><strong>实时终端</strong>
        <button id="wb-toggle-terminal" type="button" aria-expanded="${expandedTerminal}">${expandedTerminal ? "折叠" : "展开"}</button></div>
        <pre id="wb-terminal-log" class="terminal-log" tabindex="0"${expandedTerminal ? "" : " hidden"}></pre></section>
      </aside>
      <section class="wb-right"><div class="panel wb-case-controls">
        <div class="panel-head"><div><h2>测试迁移对照</h2><p id="wb-case-summary">读取当前轮次…</p></div>
        <div class="wb-case-head-actions">
          <label class="wb-pagesize">每页 <select id="wb-pagesize" aria-label="每页显示条数">
            <option value="10">10 条</option><option value="20">20 条</option><option value="50">50 条</option>
          </select></label>
          <label class="wb-follow"><input type="checkbox" id="wb-follow"${follow ? " checked" : ""}>自动跟随新译文</label>
        </div></div>
        <div id="wb-filters" class="wb-filters"></div>
        <div class="wb-search"><select id="wb-class" aria-label="筛选测试类"><option value="">全部测试类</option></select>
          <label class="search">${icon("search")}<input id="wb-query" type="search" class="field" placeholder="搜索类名、方法、槽位或说明…" aria-label="搜索测试用例" value="${esc(query)}"></label></div>
      </div><div class="wb-column-labels" aria-hidden="true"><span>Java 原测试</span><span>仓颉译文</span><span>验证结果</span></div>
      <div id="wb-cases"></div></section>
    </div>
    <dialog id="wb-drawer" class="wb-drawer"><div class="wb-drawer-head"><div><h2 id="wb-drawer-title"></h2><p id="wb-drawer-caption"></p></div>
      <div class="actions"><button class="button secondary" type="button" id="wb-copy">复制</button><button class="button secondary" type="button" id="wb-close">关闭</button></div>
      </div><div id="wb-drawer-body" class="wb-drawer-body"></div></dialog>`;
    $("#wb-batch").value = batchSize;
    $("#wb-batch").onchange = event => { batchSize = event.target.value; };
    if ($("#wb-custom-run")) {
      $("#wb-custom-run").oninput = event => {
        customRunName = event.target.value;
        const sub = $("#wb-run-subtitle");
        if (sub) sub.textContent = customRunName.trim() ? `待创建：${customRunName.trim()}` : "待创建新轮次（自动编号）";
      };
    }
    $("#wb-pagesize").value = String(pageSize);
    $("#wb-pagesize").onchange = event => { pageSize = Number(event.target.value) || PAGE_STEP; page = 1; renderCases(); };
    $("#wb-toggle-terminal").onclick = event => {
      expandedTerminal = !expandedTerminal;
      event.target.textContent = expandedTerminal ? "折叠" : "展开";
      event.target.setAttribute("aria-expanded", expandedTerminal);
      $("#wb-terminal-log").hidden = !expandedTerminal;
      if (expandedTerminal) logChanged();
    };
    $("#wb-stop").onclick = stopJob;
    $("#wb-follow").onchange = event => { follow = event.target.checked; };
    $("#wb-query").oninput = event => { query = event.target.value; page = 1; renderCases(); };
    $("#wb-class").onchange = event => { testClass = event.target.value; page = 1; renderCases(); };
    $("#wb-file-search").oninput = event => { fileFilter = event.target.value; renderFileList(); };
    $("#wb-close").onclick = () => $("#wb-drawer").close();
    $("#wb-copy").onclick = () => navigator.clipboard.writeText(currentText).then(() => notice("已复制")).catch(() => notice("复制受限，可直接选择代码文本"));
    controlsChanged();
    logChanged();
  }

  function renderSteps() {
    if (!$("#wb-steps") || !data) return;
    const headMeta = $("#wb-head-meta");
    if (headMeta && data.project) {
      const p = data.project;
      const pills = [];
      if (p.code_version) pills.push(badge(`git ${p.code_version}`, "info"));
      const models = p.configured_models || {};
      const modelSet = [...new Set([models.draft_model, models.skeleton_model, models.translation_model, models.fix_model].filter(Boolean))];
      if (modelSet.length) pills.push(badge(modelSet.join(" / "), "violet"));
      headMeta.innerHTML = pills.join("");
    }
    $("#wb-steps").innerHTML = data.steps.map(step => {
      const hint = step.wall_clock_sec != null ? fmtDuration(step.wall_clock_sec) : stepHint(step);
      const tip = step.description + (step.wall_clock_sec != null ? ` · 耗时 ${fmtDuration(step.wall_clock_sec)}` : "");
      return `<button class="wb-step ${esc(step.kind)} ${esc(step.status)} ${step.key === stageKey ? "selected" : ""}" type="button"
          data-wb-stage="${esc(step.key)}" aria-pressed="${step.key === stageKey}" title="${esc(tip)}">
        <div class="wb-step-top"><span class="wb-step-id">STEP ${step.step}</span>${hint ? `<span class="wb-step-hint">${esc(hint)}</span>` : ""}</div>
        <strong>${esc(step.name)}</strong>
        <span class="wb-step-foot"><span><i class="wb-status-dot"></i>${esc(stepLabel(step))}</span><small title="产出文件数">${step.file_count ?? 0}</small></span>
      </button>`;
    }).join("");
  }

  function fileRowHtml(row) {
    return `<button class="wb-file ${row.featured ? "featured" : ""}" data-wb-file="${esc(row.path)}" title="${esc(row.path)}" type="button">
      <span class="wb-file-name">${icon(row.featured ? "spark" : "folder")}<span class="truncate">${esc(leaf(row.path))}</span></span>
      <span class="wb-file-meta">${badge(row.partition, {"results":"good","work":"info","logs":"violet","materials":"warn"}[row.partition])}<span>${bytes(row.size)}</span></span>
    </button>`;
  }

  function renderFileList() {
    const target = $("#wb-files-area");
    if (!target) return;
    const phrase = fileFilter.trim().toLowerCase();
    const list = phrase ? lastFiles.filter(row => row.path.toLowerCase().includes(phrase)) : lastFiles;
    if (!list.length) {
      target.innerHTML = empty(lastFiles.length ? "没有匹配的文件" : "该步骤尚无产出");
      return;
    }
    const featured = list.filter(row => row.featured);
    const others = list.filter(row => !row.featured);
    let html = '<div class="wb-file-list">';
    if (featured.length) {
      html += `<div class="wb-file-group-label">关键报告与证据 · ${featured.length}</div>` + featured.map(fileRowHtml).join("");
    }
    if (others.length) {
      if (featured.length && others.length > 8 && !phrase) {
        html += `<details class="wb-file-fold"><summary>其余中间产物 · ${others.length} 个文件</summary>${others.map(fileRowHtml).join("")}</details>`;
      } else {
        if (featured.length) html += `<div class="wb-file-group-label">其他文件 · ${others.length}</div>`;
        html += others.map(fileRowHtml).join("");
      }
    }
    html += "</div>";
    target.innerHTML = html;
  }

  async function files(force = false) {
    if (!data || !$("#wb-file-step")) return;
    const step = data.steps.find(item => item.key === stageKey), target = $("#wb-files-area");
    if (!step) return;
    $("#wb-file-step").textContent = "Step " + step.step + " · " + step.name + " · " + (step.file_count ?? 0) + " 个文件";
    if (state.runName === "new") {
      lastFiles = [];
      $("#wb-file-search-wrap").hidden = true;
      target.innerHTML = empty("新轮次尚未创建");
      return;
    }
    const loadedKey = selection + "/" + stageKey;
    if (!force && target.dataset.loaded === loadedKey) return;
    try {
      const response = await api(projectUrl() + "/stages/" + encodeURIComponent(stageKey) + "/files" + runQuery());
      if (!active || loadedKey !== selection + "/" + stageKey) return;
      target.dataset.loaded = loadedKey;
      lastFiles = response.files || [];
      const searchWrap = $("#wb-file-search-wrap");
      if (searchWrap) searchWrap.hidden = lastFiles.length <= 10;
      renderFileList();
    } catch (error) {
      target.innerHTML = empty("文件清单读取失败", error.message);
    }
  }

  function snippet(row) {
    if (row.cangjie) return row.cangjie;
    if (!row.fragment?.code) return null;
    const {code, imports = []} = row.fragment;
    const prefix = imports.length ? imports.map(item => "import " + item).join("\n") + "\n" : "";
    const text = row.target_signature
      ? prefix + "@TestCase\n" + row.target_signature + " {\n" + code.split("\n").map(line => "    " + line).join("\n") + "\n}"
      : prefix + code;
    return {file: row.target_file || row.slot_id, start_line: 1, end_line: text.split("\n").length, text};
  }

  function caseCard(row, flash = false) {
    const record = snippet(row), diff = row.feedback?.findLast(item => item.after);
    const defect = row.feedback?.findLast(item => item.target_sources?.length && !item.after);
    const passed = matches(row, "verified"), blocked = matches(row, "blocked");
    const verdict = blocked ? "BLOCKED_UNSUPPORTED" : row.verdict || (row.diagnostics?.length ? "COMPILE_FAIL" : "");
    const tone = passed ? "good" : verdict === "EXEC_MISMATCH" ? "warn" : verdict === "COMPILE_FAIL" ? "bad" : blocked ? "warn" : "";
    const label = diff && passed ? "R" + diff.round + " 修复后通过" : matches(row, "difference") ? "目标库行为差异" : verdict || "待验证";
    const note = row.target_behavior_diff || row.note || row.diagnostics?.[0]?.message;
    const isExpanded = expanded.has(row.id);
    return `<article class="panel wb-card ${isExpanded ? "expanded" : ""}" data-card="${esc(row.id)}">
      <div class="wb-card-head"><div><h3>${esc(row.method || row.java_case)}</h3><span class="mono muted">${esc(row.class_name || "")}${row.slot_id ? " · " + esc(row.slot_id) : ""}</span></div>
      <button class="link-button" type="button" data-wb-expand="${esc(row.id)}" aria-expanded="${isExpanded}">${isExpanded ? "收起代码" : "展开代码"}</button></div>
      <div class="wb-card-grid">
        <div>${codeCard("Java 原始测试", row.java)}</div>
        <div class="${flash ? "wb-fresh" : ""}">${record ? codeCard(row.cangjie ? "仓颉生成测试" : "已写入片段", record) :
          `<div class="wb-placeholder">${badge(blocked ? "明确受阻" : row.target_signature ? "骨架就绪" : "等待翻译", blocked ? "warn" : "info")}
          <p>${esc(blocked ? (note || "该用例缺少对应接口") : (row.target_signature || "槽位响应落盘后显示译文。"))}</p></div>`}</div>
        <div class="wb-result"><div>${badge(label, tone, true)}</div>
          <div class="wb-results-pair"><span>Java ${resultBadge(row.java_status)}</span><span>仓颉 ${resultBadge(row.cangjie_status)}</span></div>
          ${(record && !row.cangjie) ? '<small class="muted">当前为槽位片段行号</small>' : ""}
          ${note ? `<p title="${esc(note)}" class="wb-result-note">${esc(note)}</p>` : ""}
          <div class="actions">
            ${diff ? `<button type="button" class="link-button" data-wb-diff="${esc(row.id)}">查看修复 Diff</button>` : ""}
            ${defect ? `<button type="button" class="link-button" data-wb-defect="${esc(row.id)}">查看仓颉库源码</button>` : ""}
            ${(row.killed_mutants || []).map(id => badge("杀死变异体 " + id, "green good")).join("")}</div>
        </div>
      </div></article>`;
  }

  function visible(row) {
    const phrase = query.toLowerCase().trim();
    return matches(row, filter) && (!testClass || row.class_name === testClass) &&
      (!phrase || [row.java_case, row.slot_id, row.note, row.method].some(text => String(text || "").toLowerCase().includes(phrase)));
  }

  function filtersView() {
    const rows = data?.cases || [], shown = rows.filter(visible).length;
    $("#wb-filters").innerHTML = filters.map(([key, label]) => {
      const count = rows.filter(row => matches(row, key)).length;
      if (key === "compile_fail" && count === 0 && filter !== key) return "";
      return `<button type="button" class="wb-chip ${key === filter ? "selected" : ""}" data-wb-filter="${key}"
      aria-pressed="${key === filter}">${label}<b>${count}</b></button>`;
    }).join("");
    $("#wb-case-summary").textContent = rows.length ? "匹配 " + shown + " / " + rows.length + " 条用例" : "Java 骨架落盘后显示原始测试";
  }

  function pageNumbers(current, total) {
    if (total <= 7) return Array.from({length: total}, (_, i) => i + 1);
    const nums = new Set([1, total, current - 1, current, current + 1]);
    const sorted = [...nums].filter(n => n >= 1 && n <= total).sort((a, b) => a - b);
    const out = [];
    for (let i = 0; i < sorted.length; i++) {
      if (i > 0 && sorted[i] - sorted[i - 1] > 1) out.push("…");
      out.push(sorted[i]);
    }
    return out;
  }

  function renderCases() {
    if (!$("#wb-cases") || !data) return;
    filtersView();
    const rows = data.cases.filter(visible);
    if (!rows.length) {
      $("#wb-cases").innerHTML = `<div class="panel">${empty(data.cases.length ? "没有匹配的测试" : "等待 Java 测试骨架",
        data.cases.length ? "切换状态或清空搜索词。" : "启动完整迁移后，可在这里查看源测试、对应译文与验证结果。")}</div>`;
      return;
    }
    const totalPages = Math.max(1, Math.ceil(rows.length / pageSize));
    if (page > totalPages) page = totalPages;
    if (page < 1) page = 1;
    const start = (page - 1) * pageSize;
    const sliced = rows.slice(start, start + pageSize);
    $("#wb-case-summary").textContent = `匹配 ${rows.length} / ${data.cases.length} 条用例 · 第 ${page} / ${totalPages} 页`;
    const pagerHtml = totalPages > 1
      ? `<nav class="wb-pager panel" aria-label="测试用例分页">
          <span class="muted">显示第 ${start + 1}–${start + sliced.length} 条，共 ${rows.length} 条</span>
          <div class="wb-pager-buttons">
            <button type="button" class="wb-page-btn" data-wb-page="${page - 1}"${page <= 1 ? " disabled" : ""}>上一页</button>
            ${pageNumbers(page, totalPages).map(item => item === "…"
              ? '<span class="wb-page-ellipsis">…</span>'
              : `<button type="button" class="wb-page-btn${item === page ? " current" : ""}" data-wb-page="${item}" aria-current="${item === page ? "page" : "false"}">${item}</button>`
            ).join("")}
            <button type="button" class="wb-page-btn" data-wb-page="${page + 1}"${page >= totalPages ? " disabled" : ""}>下一页</button>
          </div>
        </nav>`
      : "";
    $("#wb-cases").innerHTML = sliced.map(row => caseCard(row)).join("") + pagerHtml;
  }

  function updateCard(row, flash) {
    if (!$("#wb-cases") || !row) return;
    filtersView();
    const card = $("#wb-cases").querySelector(`[data-card="${CSS.escape(row.id)}"]`);
    if (card && visible(row)) {
      const template = document.createElement("template");
      template.innerHTML = caseCard(row, flash);
      card.replaceWith(template.content);
    } else if (card || visible(row)) renderCases();
    if (flash && follow) $("#wb-cases").querySelector(`[data-card="${CSS.escape(row.id)}"]`)?.scrollIntoView({behavior: "smooth", block: "nearest"});
  }

  function fillClasses() {
    const classes = [...new Set(data.cases.map(row => row.class_name).filter(Boolean))].sort();
    $("#wb-class").innerHTML = '<option value="">全部测试类</option>' +
      classes.map(name => `<option value="${esc(name)}">${esc(name.split(".").at(-1))}</option>`).join("");
    if (!classes.includes(testClass)) testClass = "";
    $("#wb-class").value = testClass;
  }

  async function refreshSnapshot(first = false) {
    if (!active) return;
    if (fetching && !first) { refreshAgain = true; return; }
    const epoch = generation;
    fetching = true;
    try {
      const result = await api(projectUrl() + "/workspace" + runQuery());
      if (!active || epoch !== generation) return;
      data = state.runName === "new" ? blankNewRunSnapshot(result) : result;
      if (first && data.steps?.length) {
        const preferred = data.steps.find(s => s.status === "running")
          || data.steps.find(s => s.status === "failed")
          || [...data.steps].reverse().find(s => s.file_count > 0);
        if (preferred && stageKey === "01_test_scope" && data.steps[0].status !== "failed") {
          stageKey = preferred.key;
        }
      }
      if (data.active_job?.batch_max_methods && $("#wb-batch")) {
        $("#wb-batch").value = String(data.active_job.batch_max_methods);
      }
      if (data.active_job && state.runName !== "new" && !state.active) connectJob(data.active_job);
      renderTelemetry();
      renderSteps();
      renderBanner();
      fillClasses();
      renderCases();
      files(true);
    } catch (error) {
      if (active && epoch === generation) $("#wb-cases").innerHTML = `<div class="panel">${empty("工作台读取失败", error.message)}</div>`;
    } finally {
      if (epoch === generation) {
        fetching = false;
        if (refreshAgain) { refreshAgain = false; schedule(); }
      }
    }
  }

  function schedule() {
    if (!active) return;
    clearTimeout(refreshTimer);
    refreshTimer = setTimeout(() => refreshSnapshot(), 160);
  }

  async function open() {
    if (!state.project) { view.innerHTML = `<div class="panel">${empty("未发现可运行项目")}</div>`; return; }
    const key = state.project + "/" + state.runName;
    generation++;
    active = true;
    if (key !== selection) {
      selection = key; stageKey = "01_test_scope"; testClass = ""; query = ""; filter = "all";
      fileFilter = ""; page = 1; customRunName = ""; expanded.clear(); data = null; lastFiles = [];
    }
    frame();
    await refreshSnapshot(true);
  }

  function close() {
    active = false;
    generation++;
    fetching = false;
    refreshAgain = false;
    clearTimeout(refreshTimer);
    clearTimeout(fileTimer);
  }

  const relevantJob = job => active && job.project_id === state.project && (job.cmd === "check" || job.run_name === state.runName);
  function accept(type, event, job) {
    if (!relevantJob(job)) return;
    const stage = stageAliases[event.stage] || event.stage;
    if (type.startsWith("stage_") && data) {
      const step = data.steps.find(row => row.key === stage);
      if (step) step.status = event.status || "running";
      renderSteps();
    }
    if (type === "slot_translated" || type === "slot_blocked" || type === "slot_fixed") {
      const row = data?.cases.find(item => item.slot_id === event.slot_id);
      if (row) {
        if (event.code) row.fragment = {code: event.code, imports: event.imports};
        if (type === "slot_blocked") row.translation_status = event.status;
        if (type === "slot_translated") row.translation_status = "translated";
        if (event.note) row.note = event.note;
        if (type === "slot_fixed") { row.cangjie = null; row.diagnostics = []; }
        updateCard(row, type === "slot_translated");
      } else schedule();
      if (type === "slot_fixed") schedule();
    } else if (type === "compile_done" && data) {
      const errors = (event.diagnostics || []).filter(item => item.severity === "error");
      for (const row of data.cases) {
        row.diagnostics = errors.filter(item => item.slot_id === row.slot_id);
        if (row.diagnostics.length) updateCard(row, false);
      }
      schedule();
    } else if (type === "verify_done" && data) {
      const byCase = new Map((event.items || []).map(row => [row.java_case, row]));
      for (const row of data.cases) {
        const comparison = byCase.get(row.java_case);
        if (comparison) { const id = row.id; Object.assign(row, comparison, {id}); }
      }
      renderCases();
      schedule();
    } else if (type !== "stopping") schedule();
    if (stage === stageKey) {
      clearTimeout(fileTimer);
      fileTimer = setTimeout(() => files(true), 120);
    }
  }

  function drawer(title, caption, body, text) {
    currentText = text;
    $("#wb-drawer-title").textContent = title;
    $("#wb-drawer-caption").textContent = caption;
    $("#wb-drawer-body").innerHTML = body;
    $("#wb-copy").disabled = !text;
    if (!$("#wb-drawer").open) $("#wb-drawer").showModal();
  }

  async function fileDrawer(path) {
    const current = selection;
    drawer(leaf(path), path, empty("正在读取文件…"), "");
    try {
      const rq = runQuery();
      const response = await api(projectUrl() + "/file" + (rq ? rq + "&" : "?") + "path=" + encodeURIComponent(path));
      if (!active || selection !== current) return;
      let text = response.text;
      if (response.format === "json" && !response.truncated) {
        try { text = JSON.stringify(JSON.parse(text), null, 2); } catch {}
      }
      const caption = path + " · " + bytes(response.size) + (response.truncated ? " · 已截断至 256 KB" : "");
      drawer(leaf(path), caption, response.binary ? empty("二进制文件", "可查看文件名和体积。") :
        codeCard("文件内容", {file: path, start_line: 1, end_line: text.split("\n").length, text}), text);
    } catch (error) { drawer(leaf(path), path, empty("读取文件失败", error.message), ""); }
  }

  view.addEventListener("click", event => {
    if (!active) return;
    const button = event.target.closest("button");
    if (!button) return;
    const action = button.dataset;
    if (action.liveCmd) {
      let chosenName = undefined;
      if (action.liveCmd === "run" && state.runName === "new") {
        const trimmed = customRunName.trim();
        if (trimmed) {
          if (trimmed === "new" || trimmed === "_ui_cache" || trimmed.startsWith(".") || !RUN_NAME_RE.test(trimmed)) {
            notice("轮次名不合法：仅允许字母/数字开头，含字母、数字、点、下划线或短横线");
            $("#wb-custom-run")?.focus();
            return;
          }
          const proj = state.projects.find(p => p.id === state.project);
          if (proj?.runs?.includes(trimmed)) {
            notice(`轮次名「${trimmed}」已存在，请换一个名称`);
            $("#wb-custom-run")?.focus();
            return;
          }
          chosenName = trimmed;
        }
      }
      run(action.liveCmd, action.liveCmd === "check" ? undefined : Number(batchSize), chosenName);
    }
    if (action.wbStage) { stageKey = action.wbStage; fileFilter = ""; if ($("#wb-file-search")) $("#wb-file-search").value = ""; renderSteps(); files(true); }
    if (action.wbFilter) { filter = action.wbFilter; page = 1; renderCases(); }
    if (action.wbPage) {
      page = Number(action.wbPage) || 1;
      renderCases();
      $(".wb-case-controls")?.scrollIntoView({behavior: "smooth", block: "nearest"});
    }
    if (action.wbFile) fileDrawer(action.wbFile);
    if (action.wbExpand) {
      const id = action.wbExpand;
      if (expanded.has(id)) expanded.delete(id); else expanded.add(id);
      updateCard(data.cases.find(row => row.id === id), false);
    }
    if (action.wbDiff || action.wbDefect) {
      const row = data.cases.find(item => item.id === (action.wbDiff || action.wbDefect));
      if (!row) return;
      if (action.wbDiff) {
        const item = row.feedback.findLast(record => record.after);
        drawer("单槽位修复 Diff", row.slot_id + " · R" + item.round,
          `<div class="evidence"><strong>原始诊断</strong><pre>${esc(item.evidence)}</pre></div>` + diffCard(item), item.after);
      } else {
        const item = row.feedback.findLast(record => record.target_sources?.length && !record.after);
        drawer("目标库行为证据", row.java_case,
          `<div class="evidence"><strong>实际与预期</strong><pre>${esc(item.evidence)}</pre></div><p class="note-box">${esc(item.explanation)}</p>
          <div class="snippet-stack">${item.target_sources.map(source => codeCard("仓颉业务源码", source, "", true)).join("")}</div>`,
          item.target_sources.map(source => source.text).join("\n\n"));
      }
    }
  });

  return {open, close, accept, controlsChanged, logChanged};
}
