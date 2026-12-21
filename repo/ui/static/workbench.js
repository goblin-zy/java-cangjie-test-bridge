export const liveEvents = ["stage_start","stage_done","stage_failed","stage_waiting","java_cases_ready","skeleton_ready",
  "batch_packed","slot_translated","slot_blocked","compile_done","slot_fixed","verify_done","mutate_done","workspace_changed","stopping"];

const filters = [
  ["all","全部"], ["waiting","等待翻译"], ["translated","已翻译"], ["verified","验证通过"],
  ["fixed","已修复"], ["difference","目标库差异"], ["blocked","受阻"],
];
const stageAliases = {"project_materials":"context","08_java_baseline":"08_runtime_validation","08b_mutation":"08_runtime_validation"};
const number = new Intl.NumberFormat("zh-CN", {maximumFractionDigits:1});
const bytes = size => size < 1024 ? size + " B" : number.format(size/1024) + " KiB";
const leaf = path => String(path || "").split("/").at(-1);
const formatTime = seconds => {
  const value = Math.max(0,Math.floor(seconds));
  return [Math.floor(value/60),value%60].map(n => String(n).padStart(2,"0")).join(":");
};

export function createWorkbench({view,state,api,esc,icon,badge,codeCard,diffCard,resultBadge,empty,notice,run,stopJob,connectJob}) {
  let data = null, selection = null, generation = 0, filter = "all", testClass = "", query = "", follow = true;
  let stageKey = "01_test_scope", batchSize = "12", currentText = "", expandedTerminal = true;
  let refreshTimer, fileTimer, fetching = false, refreshAgain = false, active = false;
  const expanded = new Set();
  const $ = selector => view.querySelector(selector);
  const projectUrl = () => "/api/projects/" + state.project;
  const runQuery = () => state.runName && state.runName !== "new" ? "?run=" + encodeURIComponent(state.runName) : "";
  function matches(row, mode) {
    const blocked = row.verdict === "BLOCKED_UNSUPPORTED" || row.mapping_status === "blocked" ||
      ["unsupported","blocked","deferred"].includes(row.translation_status);
    const translated = Boolean(row.cangjie || row.fragment?.code);
    switch (mode) {
      case "waiting": return !translated && !blocked;
      case "translated": return translated;
      case "verified": return row.verdict === "PASS_VERIFIED" || row.verdict === "PASS_WEAK_WARNING";
      case "fixed": return Boolean(row.feedback?.some(item => item.after));
      case "difference": return Boolean(row.target_behavior_diff || row.feedback?.some(item => item.trigger === "EXEC_MISMATCH" && !item.after));
      case "blocked": return blocked;
      default: return true;
    }
  }
  function controlsChanged() {
    if (!active || !$("#wb-timer")) return;
    const job = state.active, busy = Boolean(job);
    view.querySelectorAll("[data-live-cmd]").forEach(button => {
      button.disabled = busy || (state.runName === "new" && button.dataset.liveCmd !== "run");
    });
    $("#wb-batch").disabled = busy;
    $("#wb-stop").hidden = !job?.job_id;
    $("#wb-stop").disabled = Boolean(job?.stopping);
    $("#wb-run-status").textContent = state.runLabel;
    $("#wb-timer").textContent = busy && state.activeSince ? formatTime((Date.now()-state.activeSince)/1000) : "00:00";
  }
  setInterval(controlsChanged, 250);
  function logChanged() {
    const terminal = $("#wb-terminal-log");
    if (terminal) {
      terminal.textContent = state.terminal.join("\n") || "等待启动总控。";
      terminal.scrollTop = terminal.scrollHeight;
    }
  }
  function frame() {
    view.innerHTML = `<section class="wb-mast"><div>
      <h1>实时迁移工作台</h1><p>${esc(state.project)} <span>·</span> ${state.runName === "new" ? "待创建新轮次" : esc(state.runName)}</p></div>
      <div class="wb-controls">
        <label class="wb-batch-label">Batch 粒度 <select id="wb-batch" aria-label="Batch 粒度">
          <option value="12">每批 12 条（推荐）</option><option value="3">每批 3 条（小批）</option><option value="1">逐条 1 条</option>
        </select></label>
        <div class="actions"><button type="button" class="button primary" data-live-cmd="run">${icon("play")}启动完整迁移</button>
        <button type="button" class="button secondary" data-live-cmd="verify">仅编译验证</button>
        <button type="button" class="button secondary" data-live-cmd="mutate">运行变异检出</button>
        <button id="wb-stop" type="button" class="button wb-stop" hidden><i></i>停止</button></div>
        <span id="wb-timer" class="mono wb-timer">00:00</span>
      </div>
    </section>
    <section class="wb-flow panel"><div class="wb-flow-head"><h2>迁移进程</h2><div class="actions">
      ${badge("0-Token 程序","info",true)}${badge("SubAgent","violet",true)}${badge("反馈闭环","good",true)}</div>
      <span id="wb-run-status" role="status"></span></div><div id="wb-steps" class="wb-step-strip"></div>
    </section>
    <div class="wb-body"><aside class="wb-left">
      <section class="panel wb-files"><div class="panel-head"><div><h2>进程产出</h2><p id="wb-file-step">选择任一步骤查看真实文件</p></div></div>
        <div id="wb-files-area">${empty("等待选择阶段")}</div></section>
      <section class="terminal wb-terminal"><div class="terminal-header"><strong>实时终端</strong>
        <button id="wb-toggle-terminal" type="button" aria-expanded="${expandedTerminal}">${expandedTerminal ? "折叠" : "展开"}</button></div>
        <pre id="wb-terminal-log" class="terminal-log" tabindex="0"${expandedTerminal ? "" : " hidden"}></pre></section>
      </aside>
      <section class="wb-right"><div class="panel wb-case-controls">
        <div class="panel-head"><div><h2>测试迁移对照</h2><p id="wb-case-summary">读取当前轮次…</p></div>
        <label class="wb-follow"><input type="checkbox" id="wb-follow"${follow ? " checked" : ""}>自动跟随新译文</label></div>
        <div id="wb-filters" class="wb-filters"></div>
        <div class="wb-search"><select id="wb-class" aria-label="筛选测试类"><option value="">全部测试类</option></select>
          <label class="search">${icon("search")}<input id="wb-query" type="search" class="field" placeholder="搜索类名、方法或槽位…" aria-label="搜索测试用例" value="${esc(query)}"></label></div>
      </div><div class="wb-column-labels" aria-hidden="true"><span>Java 原测试</span><span>仓颉译文</span><span>验证结果</span></div>
      <div id="wb-cases"></div></section>
    </div>
    <dialog id="wb-drawer" class="wb-drawer"><div class="wb-drawer-head"><div><h2 id="wb-drawer-title"></h2><p id="wb-drawer-caption"></p></div>
      <div class="actions"><button class="button secondary" type="button" id="wb-copy">复制</button><button class="button secondary" type="button" id="wb-close">关闭</button></div>
      </div><div id="wb-drawer-body" class="wb-drawer-body"></div></dialog>`;
    $("#wb-batch").value = batchSize;
    $("#wb-batch").onchange = event => { batchSize=event.target.value; };
    $("#wb-toggle-terminal").onclick = event => {
      expandedTerminal=!expandedTerminal;
      event.target.textContent=expandedTerminal ? "折叠" : "展开";
      event.target.setAttribute("aria-expanded",expandedTerminal);
      $("#wb-terminal-log").hidden=!expandedTerminal;
      if (expandedTerminal) logChanged();
    };
    $("#wb-stop").onclick = stopJob;
    $("#wb-follow").onchange = event => { follow=event.target.checked; };
    $("#wb-query").oninput = event => { query=event.target.value; renderCases(); };
    $("#wb-class").onchange = event => { testClass=event.target.value; renderCases(); };
    $("#wb-close").onclick = () => $("#wb-drawer").close();
    $("#wb-copy").onclick = () => navigator.clipboard.writeText(currentText).then(() => notice("已复制")).catch(() => notice("复制受限，可直接选择代码文本"));
    controlsChanged();
    logChanged();
  }
  function renderSteps() {
    if (!$("#wb-steps") || !data) return;
    const names = {running:"运行中",done:"已完成",failed:"失败",stopped:"已停止",waiting:"待交接",pending:"未开始"};
    $("#wb-steps").innerHTML = data.steps.map(step =>
      `<button class="wb-step ${esc(step.kind)} ${esc(step.status)} ${step.key===stageKey ? "selected" : ""}" type="button"
          data-wb-stage="${esc(step.key)}" aria-pressed="${step.key===stageKey}">
        <span class="wb-step-id">STEP ${step.step}</span><strong>${esc(step.name)}</strong>
        <span class="wb-step-foot"><span><i class="wb-status-dot"></i>${names[step.status] || "未开始"}</span><small title="产出文件数">${step.file_count ?? 0}</small></span>
      </button>`).join("");
  }
  async function files(force = false) {
    if (!data || !$("#wb-file-step")) return;
    const step = data.steps.find(item => item.key === stageKey), target = $("#wb-files-area");
    if (!step) return;
    $("#wb-file-step").textContent = "Step " + step.step + " · " + step.name + " · " + (step.file_count ?? 0) + " 个文件";
    if (state.runName === "new") {
      target.innerHTML = empty("新轮次尚未创建");
      return;
    }
    const loadedKey = selection + "/" + stageKey;
    if (!force && target.dataset.loaded === loadedKey) return;
    try {
      const response = await api(projectUrl()+"/stages/"+encodeURIComponent(stageKey)+"/files"+runQuery());
      if (!active || loadedKey !== selection+"/"+stageKey) return;
      target.dataset.loaded = loadedKey;
      target.innerHTML = response.files.length ? `<div class="wb-file-list">${response.files.map(row =>
        `<button class="wb-file" data-wb-file="${esc(row.path)}" title="${esc(row.path)}" type="button">
          <span class="wb-file-name">${icon("folder")}<span class="truncate">${esc(leaf(row.path))}</span></span>
          <span class="wb-file-meta">${badge(row.partition,{"results":"good","work":"info","logs":"violet"}[row.partition])}<span>${bytes(row.size)}</span></span>
        </button>`).join("")}</div>` : empty("该步骤尚无产出");
    } catch (error) {
      target.innerHTML = empty("文件清单读取失败",error.message);
    }
  }
  function snippet(row) {
    if (row.cangjie) return row.cangjie;
    if (!row.fragment?.code) return null;
    const {code, imports=[]} = row.fragment;
    const prefix = imports.length ? imports.map(item => "import "+item).join("\n")+"\n" : "";
    const text = row.target_signature
      ? prefix+"@TestCase\n"+row.target_signature+" {\n"+code.split("\n").map(line => "    "+line).join("\n")+"\n}"
      : prefix+code;
    return {file:row.target_file || row.slot_id,start_line:1,end_line:text.split("\n").length,text};
  }
  function caseCard(row, flash=false) {
    const record = snippet(row), diff = row.feedback?.findLast(item => item.after);
    const defect = row.feedback?.findLast(item => item.target_sources?.length && !item.after);
    const passed = matches(row,"verified"), blocked = matches(row,"blocked");
    const verdict = blocked ? "BLOCKED_UNSUPPORTED" : row.verdict || (row.diagnostics?.length ? "COMPILE_FAIL" : "");
    const tone = passed ? "good" : verdict === "EXEC_MISMATCH" ? "warn" : verdict === "COMPILE_FAIL" ? "bad" : "";
    const label = diff && passed ? "R"+diff.round+" 修复后通过" : matches(row,"difference") ? "目标库行为差异" : verdict || "待验证";
    const note = row.target_behavior_diff || row.note || row.diagnostics?.[0]?.message;
    const isExpanded = expanded.has(row.id);
    return `<article class="panel wb-card ${isExpanded ? "expanded" : ""}" data-card="${esc(row.id)}">
      <div class="wb-card-head"><div><h3>${esc(row.method || row.java_case)}</h3><span class="mono muted">${esc(row.class_name || "")}${row.slot_id ? " · "+esc(row.slot_id) : ""}</span></div>
      <button class="link-button" type="button" data-wb-expand="${esc(row.id)}" aria-expanded="${isExpanded}">${isExpanded ? "收起代码" : "展开代码"}</button></div>
      <div class="wb-card-grid">
        <div>${codeCard("Java 原始测试",row.java)}</div>
        <div class="${flash ? "wb-fresh" : ""}">${record ? codeCard(row.cangjie ? "仓颉生成测试" : "已写入片段",record) :
          `<div class="wb-placeholder">${badge(blocked ? "明确受阻" : row.target_signature ? "骨架就绪" : "等待翻译",blocked ? "warn" : "info")}
          <p>${esc(blocked ? (note || "该用例缺少对应接口") : (row.target_signature || "槽位响应落盘后显示译文。"))}</p></div>`}</div>
        <div class="wb-result"><div>${badge(label,tone,true)}</div>
          <div class="wb-results-pair"><span>Java ${resultBadge(row.java_status)}</span><span>仓颉 ${resultBadge(row.cangjie_status)}</span></div>
          ${(record && !row.cangjie) ? '<small class="muted">当前为槽位片段行号</small>' : ""}
          ${note ? `<p title="${esc(note)}" class="wb-result-note">${esc(note)}</p>` : ""}
          <div class="actions">
            ${diff ? `<button type="button" class="link-button" data-wb-diff="${esc(row.id)}">查看修复 Diff</button>` : ""}
            ${defect ? `<button type="button" class="link-button" data-wb-defect="${esc(row.id)}">查看仓颉库源码</button>` : ""}
            ${(row.killed_mutants || []).map(id => badge("杀死变异体 "+id,"green good")).join("")}</div>
        </div>
      </div></article>`;
  }
  function visible(row) {
    const phrase = query.toLowerCase().trim();
    return matches(row,filter) && (!testClass || row.class_name === testClass) &&
      (!phrase || [row.java_case,row.slot_id,row.note,row.method].some(text => String(text || "").toLowerCase().includes(phrase)));
  }
  function filtersView() {
    const rows = data?.cases || [], shown = rows.filter(visible).length;
    $("#wb-filters").innerHTML = filters.map(([key,label]) =>
      `<button type="button" class="wb-chip ${key===filter ? "selected" : ""}" data-wb-filter="${key}"
      aria-pressed="${key===filter}">${label}<b>${rows.filter(row => matches(row,key)).length}</b></button>`).join("");
    $("#wb-case-summary").textContent = rows.length ? "显示 "+shown+" / "+rows.length+" 条用例" : "Java 骨架落盘后显示原始测试";
  }
  function renderCases() {
    if (!$("#wb-cases") || !data) return;
    filtersView();
    const rows = data.cases.filter(visible);
    $("#wb-cases").innerHTML = rows.length ? rows.map(row => caseCard(row)).join("") :
      `<div class="panel">${empty(data.cases.length ? "没有匹配的测试" : "等待 Java 测试骨架",
        data.cases.length ? "切换状态或清空搜索词。" : "启动完整迁移后，可在这里查看源测试、对应译文与验证结果。")}</div>`;
  }
  function updateCard(row, flash) {
    if (!$("#wb-cases")) return;
    filtersView();
    const card = $("#wb-cases").querySelector(`[data-card="${CSS.escape(row.id)}"]`);
    if (card && visible(row)) {
      const template = document.createElement("template");
      template.innerHTML = caseCard(row,flash);
      card.replaceWith(template.content);
    } else if (card || visible(row)) renderCases();
    if (flash && follow) $("#wb-cases").querySelector(`[data-card="${CSS.escape(row.id)}"]`)?.scrollIntoView({behavior:"smooth",block:"nearest"});
  }
  function fillClasses() {
    const classes = [...new Set(data.cases.map(row => row.class_name).filter(Boolean))].sort();
    $("#wb-class").innerHTML = '<option value="">全部测试类</option>' +
      classes.map(name => `<option value="${esc(name)}">${esc(name.split(".").at(-1))}</option>`).join("");
    if (!classes.includes(testClass)) testClass="";
    $("#wb-class").value=testClass;
  }
  async function refreshSnapshot(first = false) {
    if (!active) return;
    if (fetching && !first) { refreshAgain = true; return; }
    const epoch = generation;
    fetching = true;
    try {
      const result = await api(projectUrl()+"/workspace"+runQuery());
      if (!active || epoch!==generation) return;
      data = state.runName === "new" ? {...result,cases:[],steps:result.steps.map(item => ({...item,status:"pending",file_count:0}))} : result;
      if (data.active_job?.batch_max_methods && $("#wb-batch")) {
        $("#wb-batch").value = String(data.active_job.batch_max_methods);
      }
      if (data.active_job && state.runName !== "new" && !state.active) connectJob(data.active_job);
      renderSteps();
      fillClasses();
      renderCases();
      files(true);
    } catch (error) {
      if (active && epoch===generation) $("#wb-cases").innerHTML = `<div class="panel">${empty("工作台读取失败",error.message)}</div>`;
    } finally {
      if (epoch===generation) {
        fetching = false;
        if (refreshAgain) { refreshAgain=false; schedule(); }
      }
    }
  }
  function schedule() {
    if (!active) return;
    clearTimeout(refreshTimer);
    refreshTimer=setTimeout(() => refreshSnapshot(),140);
  }
  async function open() {
    if (!state.project) { view.innerHTML=`<div class="panel">${empty("未发现可运行项目")}</div>`; return; }
    const key = state.project+"/"+state.runName;
    generation++;
    active = true;
    if (key!==selection) {
      selection=key; stageKey="01_test_scope"; testClass=""; query=""; filter="all"; expanded.clear(); data=null;
    }
    frame();
    await refreshSnapshot(true);
  }
  function close() {
    active=false;
    generation++;
    fetching=false;
    refreshAgain=false;
    clearTimeout(refreshTimer);
    clearTimeout(fileTimer);
  }
  const relevantJob = job => active && job.project_id===state.project && job.run_name===state.runName;
  function accept(type,event,job) {
    if (!relevantJob(job)) return;
    const stage = stageAliases[event.stage] || event.stage;
    if (type.startsWith("stage_") && data) {
      const step = data.steps.find(row => row.key===stage);
      if (step) step.status=event.status || "running";
      renderSteps();
    }
    if (type==="slot_translated" || type==="slot_blocked" || type==="slot_fixed") {
      const row = data?.cases.find(item => item.slot_id===event.slot_id);
      if (row) {
        if (event.code) row.fragment={code:event.code,imports:event.imports};
        if (type==="slot_blocked") row.translation_status=event.status;
        if (type==="slot_translated") row.translation_status="translated";
        if (event.note) row.note=event.note;
        if (type==="slot_fixed") { row.cangjie=null; row.diagnostics=[]; }
        updateCard(row,type==="slot_translated");
      } else schedule();
      if (type==="slot_fixed") schedule();
    } else if (type==="compile_done" && data) {
      const errors=event.diagnostics.filter(item => item.severity==="error");
      for (const row of data.cases) {
        row.diagnostics=errors.filter(item => item.slot_id===row.slot_id);
        if (row.diagnostics.length) updateCard(row,false);
      }
      schedule();
    } else if (type==="verify_done" && data) {
      const byCase=new Map(event.items.map(row => [row.java_case,row]));
      for (const row of data.cases) {
        const comparison=byCase.get(row.java_case);
        if (comparison) { const id=row.id; Object.assign(row,comparison,{id}); }
      }
      renderCases();
      schedule();
    } else if (type!=="stopping") schedule();
    if (stage===stageKey) {
      clearTimeout(fileTimer);
      fileTimer=setTimeout(() => files(true),120);
    }
  }
  function drawer(title,caption,body,text) {
    currentText=text;
    $("#wb-drawer-title").textContent=title;
    $("#wb-drawer-caption").textContent=caption;
    $("#wb-drawer-body").innerHTML=body;
    $("#wb-copy").disabled=!text;
    if (!$("#wb-drawer").open) $("#wb-drawer").showModal();
  }
  async function fileDrawer(path) {
    const current=selection;
    drawer(leaf(path),path,empty("正在读取文件…"),"");
    try {
      const response=await api(projectUrl()+"/file"+runQuery()+"&path="+encodeURIComponent(path));
      if (!active || selection!==current) return;
      let text=response.text;
      if (response.format==="json" && !response.truncated) {
        try { text=JSON.stringify(JSON.parse(text),null,2); } catch {}
      }
      const caption=path+" · "+bytes(response.size)+(response.truncated ? " · 已截断至 256 KB" : "");
      drawer(leaf(path),caption,response.binary ? empty("二进制文件","可查看文件名和体积。") :
        codeCard("文件内容",{file:path,start_line:1,end_line:text.split("\n").length,text}),text);
    } catch(error) { drawer(leaf(path),path,empty("读取文件失败",error.message),""); }
  }
  view.addEventListener("click",event => {
    if (!active) return;
    const button=event.target.closest("button");
    if (!button) return;
    const action=button.dataset;
    if (action.liveCmd) run(action.liveCmd,Number(batchSize));
    if (action.wbStage) { stageKey=action.wbStage; renderSteps(); files(true); }
    if (action.wbFilter) { filter=action.wbFilter; renderCases(); }
    if (action.wbFile) fileDrawer(action.wbFile);
    if (action.wbExpand) {
      const id=action.wbExpand;
      if (expanded.has(id)) expanded.delete(id); else expanded.add(id);
      updateCard(data.cases.find(row => row.id===id),false);
    }
    if (action.wbDiff || action.wbDefect) {
      const row=data.cases.find(item => item.id===(action.wbDiff || action.wbDefect));
      if (action.wbDiff) {
        const item=row.feedback.findLast(record => record.after);
        drawer("单槽位修复 Diff",row.slot_id+" · R"+item.round,
          `<div class="evidence"><strong>原始诊断</strong><pre>${esc(item.evidence)}</pre></div>`+diffCard(item),item.after);
      } else {
        const item=row.feedback.findLast(record => record.target_sources?.length && !record.after);
        drawer("目标库行为证据",row.java_case,
          `<div class="evidence"><strong>实际与预期</strong><pre>${esc(item.evidence)}</pre></div><p class="note-box">${esc(item.explanation)}</p>
          <div class="snippet-stack">${item.target_sources.map(source => codeCard("仓颉业务源码",source,"",true)).join("")}</div>`,
          item.target_sources.map(source => source.text).join("\n\n"));
      }
    }
  });
  return {open,close,accept,controlsChanged,logChanged};
}
